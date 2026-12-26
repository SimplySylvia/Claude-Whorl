"""Work that the web doesn't wait for."""

import time

import redis
import stripe
from celery import Celery

queue = Celery("orders", broker="redis://redis")
store = redis.Redis()


@queue.task(name="orders.charge")
def charge(number):
    for attempt in range(3):
        try:
            stripe.PaymentIntent.create(amount=100, currency="usd", metadata={"order": number})
            return
        except stripe.APIConnectionError:  # WH007
            time.sleep(2**attempt)


@queue.task(name="orders.tell")
def tell(number):
    for attempt in range(3):
        try:
            return store.publish("orders", number)
        except redis.ConnectionError:
            time.sleep(2**attempt)
    raise RuntimeError(f"order {number} was never told")


@queue.task(name="orders.tidy")
def tidy(waiting):
    for number in waiting:
        if number < 0:
            waiting.remove(number)  # WH003
    for number in list(waiting):
        if number == 0:
            waiting.remove(number)


@queue.on_after_configure.connect
def plan(sender, **_):
    sender.add_periodic_task(3600.0, tidy.s([]), name="tidy every hour")
