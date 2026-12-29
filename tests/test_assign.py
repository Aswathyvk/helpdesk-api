from sqlalchemy import select

from app.models import User
from test_api import login, new_ticket


def make_role(session_factory, email, role):
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        user.role = role
        db.commit()
        return user.id


def setup(client, session_factory):
    emp = login(client, "emp@test.com")
    boss = login(client, "boss@test.com")
    fixer = login(client, "fixer@test.com")
    make_role(session_factory, "boss@test.com", "admin")
    fixer_id = make_role(session_factory, "fixer@test.com", "support")
    url = f"/tickets/{new_ticket(client, emp)}/assign"
    return emp, boss, fixer, fixer_id, url


def test_admin_can_assign(client, session_factory):
    emp, boss, fixer, fixer_id, url = setup(client, session_factory)

    res = client.patch(url, json={"support_id": fixer_id}, headers=boss)

    assert res.status_code == 200
    assert res.json()["assigned_to"] == fixer_id


def test_support_cannot_assign(client, session_factory):
    emp, boss, fixer, fixer_id, url = setup(client, session_factory)

    res = client.patch(url, json={"support_id": fixer_id}, headers=fixer)

    assert res.status_code == 403


def test_cannot_assign_to_employee(client, session_factory):
    emp, boss, fixer, fixer_id, url = setup(client, session_factory)

    # id 1 is the first user: the employee
    res = client.patch(url, json={"support_id": 1}, headers=boss)

    assert res.status_code == 400