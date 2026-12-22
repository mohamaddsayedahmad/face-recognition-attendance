"""
Camera attendance session for the desktop app.

Loads the enrolled students' face data from the database and runs the camera
loop in ai/camera_loop.py, which recognises faces and requires a blink before
anyone is signed in.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Optional

import numpy as np

from ai.camera_loop import run_attendance_loop
from ai.face_recognizer import KnownFaceStore
from database import get_face_users_for_course, sign_in_student, sign_out_student
from encrypt import decrypt_data

logger = logging.getLogger(__name__)


def load_known_faces(
    course_id: int, teacher_account_id: Optional[int] = None
) -> KnownFaceStore:
    """Return the face data of students enrolled in a course (optionally one teacher's)."""
    store = KnownFaceStore()
    for row in get_face_users_for_course(course_id, teacher_account_id):
        if row["face_encoding"] is None:
            continue
        try:
            encoding = np.array(json.loads(decrypt_data(row["face_encoding"])), dtype="float32")
            if encoding.shape != (128,):
                raise ValueError(f"unexpected shape {encoding.shape}")
        except Exception as exc:
            # One unreadable student must not stop the session for everyone else
            logger.warning("Cannot read face data for %s: %s", row["student_uid"], exc)
            continue
        store.add_student(row["student_uid"], row["name"], [encoding])
    return store


def run_attendance_system(
    course_id: int,
    teacher_account_id: Optional[int] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """
    Run a camera session until the user presses 'q' in the video window or
    stop_event is set. Signed-in students are signed out when it ends.
    """
    run_attendance_loop(
        store=load_known_faces(course_id, teacher_account_id),
        course_id=course_id,
        sign_in_callback=lambda uid, _name: sign_in_student(uid, course_id),
        sign_out_callback=lambda uid, _name: sign_out_student(uid, course_id),
        stop_event=stop_event,
        enable_liveness=True,
    )
