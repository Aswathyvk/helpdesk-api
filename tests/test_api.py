from sqlalchemy import select

from app.models import User


def login(client, email):
    data = {"email": email, "password": "password123"}
    client.post("/register", json=data)
    res = client.post("/login", data={"username": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def new_ticket(client, headers):
    res = client.post("/tickets", json={"title": "Laptop broken"}, headers=headers)
    return res.json()["id"]


def test_employee_cannot_change_status(client):
    emp = login(client, "emp@test.com")
    ticket_id = new_ticket(client, emp)

    res = client.patch(f"/tickets/{ticket_id}", json={"status": "in_progress"}, headers=emp)

    assert res.status_code == 403


def test_employee_cannot_see_others_ticket(client):
    ticket_id = new_ticket(client, login(client, "a@test.com"))
    other = login(client, "b@test.com")

    res = client.get(f"/tickets/{ticket_id}", headers=other)

    assert res.status_code == 404


def test_support_follows_rules(client, session_factory):
    support = login(client, "support@test.com")
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "support@test.com"))
        user.role = "support"
        db.commit()
    url = f"/tickets/{new_ticket(client, support)}"

    jump = client.patch(url, json={"status": "closed"}, headers=support)
    step = client.patch(url, json={"status": "in_progress"}, headers=support)

    assert jump.status_code == 409
    assert step.status_code == 200