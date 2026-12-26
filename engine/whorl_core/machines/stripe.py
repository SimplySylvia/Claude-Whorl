"""The states that Stripe gives to a payment and to a subscription, as its documentation tells them."""

from typing import NamedTuple


class Vendor(NamedTuple):
    """
    A state machine that runs at another company.

    Attributes
    ----------
    id : str
        The last part of its picture's id.
    kind : str
        The type's name in Stripe's own library, such as ``PaymentIntent``.
    told : str
        The page that describes it.
    states : dict of str to str
        What each state means, in a few words.
    moves : tuple of (str, str, str)
        The state before, the state after, and what happens in between. ``*`` is any state.
    ends : frozenset of str
        The states that nothing leaves.
    start : str or None
        The one it begins in. None when there are several.
    events : dict of str to str
        The state that each event tells about. An event that comes with any state isn't here.
    """

    id: str
    kind: str
    told: str
    states: dict
    moves: tuple
    ends: frozenset
    start: str | None
    events: dict


PAYMENT = Vendor(
    "payment-intent",
    "PaymentIntent",
    "docs.stripe.com/payments/paymentintents/lifecycle",
    {
        "requires_payment_method": "waits for a way to pay",
        "requires_confirmation": "waits for the go-ahead",
        "requires_action": "the customer must do something",
        "processing": "the bank takes its time",
        "requires_capture": "the money is on hold",
        "succeeded": "paid",
        "canceled": "called off",
    },
    (
        ("requires_payment_method", "requires_confirmation", "way to pay given"),
        ("requires_confirmation", "requires_action", "more is needed"),
        ("requires_confirmation", "processing", "confirmed"),
        ("requires_confirmation", "requires_capture", "on hold"),
        ("requires_confirmation", "succeeded", "paid"),
        ("requires_confirmation", "requires_payment_method", "declined"),
        ("requires_action", "processing", "the customer did it"),
        ("requires_action", "requires_capture", "the customer did it"),
        ("requires_action", "succeeded", "the customer did it"),
        ("requires_action", "requires_payment_method", "the customer didn't"),
        ("processing", "succeeded", "the money came"),
        ("processing", "requires_payment_method", "the bank said no"),
        ("requires_capture", "succeeded", "captured"),
        ("requires_capture", "processing", "captured, slowly"),
        ("*", "canceled", "canceled · unless succeeded"),
    ),
    frozenset(("succeeded", "canceled")),
    "requires_payment_method",
    {
        "payment_intent.payment_failed": "requires_payment_method",
        "payment_intent.requires_action": "requires_action",
        "payment_intent.processing": "processing",
        "payment_intent.amount_capturable_updated": "requires_capture",
        "payment_intent.succeeded": "succeeded",
        "payment_intent.canceled": "canceled",
    },
)
"""A payment. A call that gives the way to pay and confirms at once passes over
``requires_confirmation``. A payment can rarely be canceled while it is ``processing``."""

SUBSCRIPTION = Vendor(
    "subscription",
    "Subscription",
    "docs.stripe.com/billing/subscriptions/overview",
    {
        "incomplete": "waits for the first payment",
        "trialing": "in its trial",
        "active": "in good standing",
        "incomplete_expired": "the first payment never came",
        "paused": "sends no invoices",
        "past_due": "a payment is missing",
        "unpaid": "Stripe stopped trying",
        "canceled": "over",
    },
    (
        ("incomplete", "active", "first invoice paid"),
        ("incomplete", "incomplete_expired", "not paid in 23 hours"),
        ("trialing", "active", "trial over"),
        ("trialing", "past_due", "trial over, payment fails"),
        ("trialing", "paused", "trial over, no way to pay"),
        ("active", "past_due", "a payment fails"),
        ("active", "paused", "paused"),
        ("paused", "active", "resumed"),
        ("past_due", "active", "paid"),
        ("past_due", "unpaid", "every retry failed"),
        ("past_due", "canceled", "every retry failed"),
        ("unpaid", "active", "paid"),
        ("*", "canceled", "canceled · unless incomplete_expired"),
    ),
    frozenset(("incomplete_expired", "canceled")),
    None,
    {"customer.subscription.deleted": "canceled", "customer.subscription.paused": "paused"},
)
"""A subscription. What follows ``past_due`` is a setting in Stripe's dashboard, so both ways are drawn."""

STRIPE = (PAYMENT, SUBSCRIPTION)
"""All that are known."""
