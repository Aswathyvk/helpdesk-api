from sqlalchemy import select

from app.models import User
from app.notify import send_status_email
from test_api import login, new_ticket


def test_status_change_queues_email(client, session_factory, monkeypatch):
    sent = []
    # Fake the queue: just remember what was sent.
    monkeypatch.setattr(send_status_email, "delay", lambda *args: sent.append(args))
    support = login(client, "support@test.com")
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "support@test.com"))
        user.role = "support"
        db.commit()
    ticket_id = new_ticket(client, support)

    client.patch(f"/tickets/{ticket_id}", json={"status": "in_progress"}, headers=support)

    assert sent == [("support@test.com", ticket_id, "in_progress")]