from types import SimpleNamespace

from app.security import allowed_visibilities, is_department_member


def make_user(role: str, department_ids: list[int]):
    return SimpleNamespace(
        role=role,
        departments=[SimpleNamespace(id=department_id) for department_id in department_ids],
    )


def make_department(department_id: int):
    return SimpleNamespace(id=department_id)


def test_employee_without_membership_gets_public_and_internal():
    user = make_user("employee", [])
    assert allowed_visibilities(user, make_department(3)) == ["public", "internal"]
    assert is_department_member(user, make_department(3)) is False


def test_department_member_gets_department_visibility():
    user = make_user("employee", [3])
    assert allowed_visibilities(user, make_department(3)) == [
        "public",
        "internal",
        "department",
    ]
    assert is_department_member(user, make_department(3)) is True


def test_membership_does_not_leak_to_other_departments():
    user = make_user("employee", [3])
    assert allowed_visibilities(user, make_department(4)) == ["public", "internal"]


def test_admin_gets_department_visibility_everywhere():
    user = make_user("admin", [])
    assert allowed_visibilities(user, make_department(9)) == [
        "public",
        "internal",
        "department",
    ]
    assert is_department_member(user, make_department(9)) is True
