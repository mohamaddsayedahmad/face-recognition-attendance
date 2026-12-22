"""
Access-control tests: who may read and change which attendance data.

- Students only ever see their own attendance records.
- Teachers can only act on courses assigned to them.
- Admins keep full access.
"""

from __future__ import annotations

import warnings

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.security import create_access_token
from core.entities import Student

V1 = "/api/v1"
PASSWORD = "TeacherPass1!"


@pytest.fixture
def client():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with TestClient(app) as c:
            yield c


def _login(client, username, password, role) -> dict:
    resp = client.post(
        f"{V1}/auth/login",
        json={"username": username, "password": password, "role": role},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def world(client, student_repo, auth_service):
    """Two courses, two teachers (one course each), two students with records."""
    admin = _login(client, "admin", "admin123", "admin")

    courses = {}
    for code in ("OWN", "OTHER"):
        resp = client.post(f"{V1}/courses/", headers=admin, json={"code": code, "name": code})
        courses[code] = resp.json()["id"]

    teacher_ids = {}
    for username, code in (("t_own", "OWN"), ("t_other", "OTHER")):
        resp = client.post(
            f"{V1}/admin/register-teacher",
            headers=admin,
            json={
                "username": username, "name": username, "email": f"{username}@example.com",
                "password": PASSWORD, "course_ids": [courses[code]],
            },
        )
        assert resp.status_code == 201, resp.text
        teacher_ids[username] = auth_service._accounts.get_by_username_and_role(
            username, "teacher"
        ).id

    for uid in ("S1", "S2"):
        student_repo.save(Student(student_uid=uid, name=uid, email=f"{uid}@example.com"), None)
        for code, teacher in (("OWN", "t_own"), ("OTHER", "t_other")):
            resp = client.post(
                f"{V1}/courses/enroll",
                headers=admin,
                json={
                    "student_uid": uid, "course_id": courses[code],
                    "teacher_account_id": teacher_ids[teacher],
                },
            )
            assert resp.status_code == 204, resp.text
            client.post(f"{V1}/attendance/sign-in/{courses[code]}/{uid}", headers=admin)

    auth_service.create_account("stud1", "StudentPass1", "student", student_uid="S1")

    return {
        "admin": admin,
        "teacher": _login(client, "t_own", PASSWORD, "teacher"),
        "own": courses["OWN"],
        "other": courses["OTHER"],
        "teacher_ids": teacher_ids,
    }


class TestStudentAccess:

    def test_student_sees_only_own_records(self, client, world):
        headers = _login(client, "stud1", "StudentPass1", "student")
        resp = client.get(f"{V1}/attendance/", headers=headers)
        assert resp.status_code == 200
        assert len(resp.json()) == 2
        assert {r["student_uid"] for r in resp.json()} == {"S1"}

    def test_course_filter_does_not_widen_access(self, client, world):
        headers = _login(client, "stud1", "StudentPass1", "student")
        resp = client.get(f"{V1}/attendance/?course_id={world['own']}", headers=headers)
        assert [r["student_uid"] for r in resp.json()] == ["S1"]

    def test_account_without_student_uid_is_denied(self, client, world):
        token = create_access_token("unlinked", "student", account_id=999, student_uid=None)
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get(f"{V1}/attendance/", headers=headers).status_code == 403


COURSE_ACTIONS = [
    ("post", "/attendance/sign-in/{course}/S1"),
    ("post", "/attendance/sign-out/{course}/S1"),
    ("post", "/attendance/finalize/{course}"),
    ("post", "/attendance/notify-absent/{course}"),
    ("get", "/attendance/stats/{course}"),
    ("get", "/attendance/overview/{course}"),
    ("get", "/courses/{course}/students"),
]


@pytest.mark.parametrize("method,path", COURSE_ACTIONS)
class TestCourseScoping:

    def test_teacher_allowed_on_own_course(self, client, world, method, path):
        url = V1 + path.format(course=world["own"])
        assert getattr(client, method)(url, headers=world["teacher"]).status_code == 200

    def test_teacher_denied_on_other_course(self, client, world, method, path):
        url = V1 + path.format(course=world["other"])
        assert getattr(client, method)(url, headers=world["teacher"]).status_code == 403

    def test_admin_allowed_on_any_course(self, client, world, method, path):
        url = V1 + path.format(course=world["other"])
        assert getattr(client, method)(url, headers=world["admin"]).status_code == 200

    def test_student_denied(self, client, world, method, path):
        headers = _login(client, "stud1", "StudentPass1", "student")
        url = V1 + path.format(course=world["own"])
        assert getattr(client, method)(url, headers=headers).status_code == 403


def test_denied_finalize_changes_nothing(client, world, attendance_repo):
    client.post(f"{V1}/attendance/finalize/{world['other']}", headers=world["teacher"])
    assert {r.status for r in attendance_repo.get_all(world["other"])} == {"Present"}


class TestEnrollment:

    def _enroll(self, client, headers, course_id, teacher_id=None):
        return client.post(
            f"{V1}/courses/enroll",
            headers=headers,
            json={"student_uid": "S1", "course_id": course_id, "teacher_account_id": teacher_id},
        )

    def test_teacher_can_enroll_in_own_course_under_own_account(
        self, client, world, enrollment_repo
    ):
        assert self._enroll(client, world["teacher"], world["own"]).status_code == 204
        mine = enrollment_repo.get_students_for_course(
            world["own"], world["teacher_ids"]["t_own"]
        )
        assert "S1" in {s.student_uid for s in mine}

    def test_teacher_cannot_enroll_in_other_course(self, client, world):
        assert self._enroll(client, world["teacher"], world["other"]).status_code == 403

    def test_teacher_cannot_enroll_under_another_teacher(self, client, world):
        resp = self._enroll(
            client, world["teacher"], world["own"], world["teacher_ids"]["t_other"]
        )
        assert resp.status_code == 403

    def test_admin_can_enroll_under_any_teacher(self, client, world):
        resp = self._enroll(
            client, world["admin"], world["other"], world["teacher_ids"]["t_other"]
        )
        assert resp.status_code == 204
