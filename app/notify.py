import os
import time

from celery import Celery

# Docker gives Redis address. Laptop has none.
REDIS_URL = os.getenv("REDIS_URL")

celery_app = Celery("helpdesk", broker=REDIS_URL or "memory://")

# No Redis (laptop, tests) -> do the job right here, no worker needed.
celery_app.conf.task_always_eager = REDIS_URL is None
# Redis down -> give up fast, do not hang the request.
celery_app.conf.broker_transport_options = {"socket_connect_timeout": 2}
celery_app.conf.task_publish_retry_policy = {"max_retries": 1}


@celery_app.task(
    name="send_status_email",
    autoretry_for=(ConnectionError,),  # email server unreachable -> try again
    retry_backoff=True,
    max_retries=3,
)
def send_status_email(email: str, ticket_id: int, status: str) -> None:
    time.sleep(3)  # pretend email is slow
    print(f"EMAIL to {email}: ticket {ticket_id} is now {status}", flush=True)