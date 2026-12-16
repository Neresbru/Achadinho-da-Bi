import os
from celery import Celery
from .connectors import connectors

queue = Celery("hub", broker=os.environ["REDIS_URL"])
queue.conf.update(accept_content=["json"], task_serializer="json", task_time_limit=60)


@queue.task(
    rate_limit="5/m",
    autoretry_for=(TimeoutError, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def check_connector(name):
    return connectors[name].test_connection()
