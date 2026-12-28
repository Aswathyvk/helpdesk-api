import time


def send_status_email(email: str, ticket_id: int, status: str) -> None:
    time.sleep(3)  # pretend email is slow
    print(f"EMAIL to {email}: ticket {ticket_id} is now {status}", flush=True)