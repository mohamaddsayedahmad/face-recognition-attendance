"""
Camera session tests: recognition, the blink check and sign-in/sign-out.

The camera, the video window and the face_recognition library are replaced with
fakes, so these run without a webcam. They test the session logic, not the
accuracy of face recognition or blink detection on real people.
"""

from __future__ import annotations

import json
import sys
import threading
import types

import numpy as np
import pytest

import ai.camera_loop as camera_loop
from ai.face_recognizer import KnownFaceStore

cv2 = pytest.importorskip("cv2")

BBOX_SMALL = (10, 60, 60, 10)  # top, right, bottom, left in the reduced frame
ALICE = np.zeros(128)
BOB = np.full(128, 0.5)
STRANGER = np.full(128, -0.5)

EYE_OPEN = [(0, 10), (5, 4), (10, 4), (15, 10), (10, 16), (5, 16)]
EYE_CLOSED = [(0, 10), (5, 10), (10, 10), (15, 10), (10, 10), (5, 10)]


class FakeScene:
    """What the camera sees: one face per frame, chosen by frame number."""

    def __init__(self, frames, face_at, eyes_closed_at):
        self.frames = frames
        self.face_at = face_at
        self.eyes_closed_at = eyes_closed_at
        self.frame = 0
        self.released = False
        self.stop_event = threading.Event()
        self._rng = np.random.default_rng(0)

    # cv2.VideoCapture interface
    def read(self):
        self.frame += 1
        if self.frame > self.frames:
            self.stop_event.set()
        return True, self._rng.integers(0, 255, (480, 640, 3), dtype=np.uint8)

    def release(self):
        self.released = True


@pytest.fixture
def run_session(monkeypatch):
    def _run(store, face_at, eyes_closed_at, frames=60, liveness=True, sign_in=None):
        scene = FakeScene(frames, face_at, eyes_closed_at)

        fr = types.ModuleType("face_recognition")
        fr.face_locations = lambda *a, **k: [BBOX_SMALL]
        fr.face_encodings = lambda *a, **k: [scene.face_at(scene.frame)]
        fr.face_distance = lambda known, probe: np.linalg.norm(known - probe, axis=1)

        def landmarks(*_a, **_k):
            eye = EYE_CLOSED if scene.eyes_closed_at(scene.frame) else EYE_OPEN
            return [{"left_eye": eye, "right_eye": eye}]

        fr.face_landmarks = landmarks
        monkeypatch.setitem(sys.modules, "face_recognition", fr)
        monkeypatch.setattr(camera_loop, "_open_camera", lambda *a: scene)
        monkeypatch.setattr(camera_loop, "_ensure_highgui", lambda: None)
        monkeypatch.setattr(cv2, "imshow", lambda *a: None)
        monkeypatch.setattr(cv2, "waitKey", lambda *a: -1)
        monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)

        ins, outs = [], []
        camera_loop.run_attendance_loop(
            store=store,
            course_id=1,
            sign_in_callback=sign_in or (lambda uid, name: ins.append(uid)),
            sign_out_callback=lambda uid, name: outs.append(uid),
            stop_event=scene.stop_event,
            enable_liveness=liveness,
        )
        assert scene.released
        return ins, outs

    return _run


@pytest.fixture
def store():
    s = KnownFaceStore()
    s.add_student("A1", "Alice", [ALICE])
    s.add_student("B1", "Bob", [BOB])
    return s


def always(value):
    return lambda _frame: value


def blink(frame):
    return frame in (20, 21, 22)


def test_blink_signs_in_once_and_out_at_the_end(run_session, store):
    assert run_session(store, always(ALICE), blink) == (["A1"], ["A1"])


def test_repeated_blinks_still_give_one_sign_in(run_session, store):
    ins, outs = run_session(store, always(ALICE), lambda f: f % 10 in (0, 1, 2))
    assert (ins, outs) == (["A1"], ["A1"])


def test_no_blink_means_no_sign_in_and_no_sign_out(run_session, store):
    """A printed photo is recognised but never blinks."""
    assert run_session(store, always(ALICE), always(False), frames=200) == ([], [])


def test_unknown_person_is_never_signed_in(run_session, store):
    assert run_session(store, always(STRANGER), blink) == ([], [])


def test_blink_by_one_person_does_not_confirm_another(run_session, store):
    """Alice blinks, then Bob's photo is held in exactly the same place."""
    ins, _ = run_session(store, lambda f: ALICE if f < 30 else BOB, blink, frames=90)
    assert ins == ["A1"]


def test_failed_save_is_retried_and_not_signed_out(run_session, store):
    def broken(uid, name):
        raise OSError("database is locked")

    _, outs = run_session(store, always(ALICE), blink, sign_in=broken)
    assert outs == []


def test_liveness_can_be_disabled(run_session, store):
    ins, _ = run_session(store, always(ALICE), always(False), liveness=False)
    assert ins == ["A1"]


def test_camera_failure_is_reported(monkeypatch, store):
    class DeadCamera:
        def read(self):
            return False, None

        def release(self):
            pass

    monkeypatch.setattr(camera_loop, "_open_camera", lambda *a: DeadCamera())
    monkeypatch.setattr(camera_loop, "_ensure_highgui", lambda: None)
    monkeypatch.setattr(camera_loop.time, "sleep", lambda _s: None)
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    with pytest.raises(RuntimeError, match="stopped sending images"):
        camera_loop.run_attendance_loop(store, 1, lambda *a: None, lambda *a: None)


class TestDesktopEntryPoint:
    """attendance.py: database -> camera loop -> attendance table."""

    @pytest.fixture
    def course(self):
        import database

        database.init_db()
        database.create_account("t1", "Passw0rd1", "teacher")
        database.create_account("t2", "Passw0rd1", "teacher")
        database.add_course("CS1", "Course")
        course_id = database.get_courses()[0]["id"]
        for uid, enc, teacher in (("A1", ALICE, "t1"), ("B1", BOB, "t2")):
            database.add_user(uid, f"{uid}@example.com", enc, uid)
            database.enroll_student_in_course(uid, course_id, database.get_account_id(teacher))
        return course_id

    def test_only_enrolled_faces_of_that_teacher_are_loaded(self, course):
        import attendance
        import database

        assert set(attendance.load_known_faces(course).names_by_uid) == {"A1", "B1"}
        t1 = database.get_account_id("t1")
        assert set(attendance.load_known_faces(course, t1).names_by_uid) == {"A1"}

    def test_unreadable_face_data_is_skipped(self, course):
        import attendance
        from infrastructure.database.connection import get_connection

        with get_connection() as conn:
            conn.execute("UPDATE users SET face_encoding = ? WHERE student_uid = 'B1'", (b"bad",))
        assert set(attendance.load_known_faces(course).names_by_uid) == {"A1"}

    def test_session_uses_liveness_and_saves_attendance(self, monkeypatch, course, attendance_repo):
        import attendance

        calls = {}

        def fake_loop(**kwargs):
            calls.update(kwargs)
            kwargs["sign_in_callback"]("A1", "Alice")
            kwargs["sign_out_callback"]("A1", "Alice")

        monkeypatch.setattr(attendance, "run_attendance_loop", fake_loop)
        stop = threading.Event()
        attendance.run_attendance_system(course, stop_event=stop)

        assert calls["enable_liveness"] is True
        assert calls["stop_event"] is stop
        (record,) = attendance_repo.get_all(course)
        assert record.student_uid == "A1"
        assert record.status == "Present"
        assert record.sign_in_time and record.sign_out_time


def test_face_data_is_stored_encrypted():
    import database
    from infrastructure.database.connection import get_connection

    database.init_db()
    database.add_user("Alice", "a@example.com", ALICE, "A1")
    with get_connection() as conn:
        blob = conn.execute("SELECT face_encoding FROM users").fetchone()[0]
    with pytest.raises(Exception):
        json.loads(blob)
