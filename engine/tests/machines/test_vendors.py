"""The states that Stripe keeps: which code asks for them, and what the page shows."""

import pytest

from whorl_core.export.make import make_map
from whorl_core.machines.stripe import STRIPE
from whorl_core.mapfile.check import check_graph

IMPORT = "import Stripe from 'stripe'\n"


@pytest.fixture
def asked(git, write):
    """
    Map one file and list what it asks of Stripe.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes the code. Gives the machine, the state and the line of each place, by their order on the page.
    """

    def run(code, file="src/a.ts"):
        """
        Map the code.

        Parameters
        ----------
        code : str
            What the file holds.
        file : str
            Its path.

        Returns
        -------
        list of tuple of (str, str, int)
            The places.
        """
        write({file: code})
        graph, _ = make_map(git.root, print)
        assert check_graph(graph) == []
        rows = [box for box in graph["nodes"] if box["id"].startswith("sm-index") and "vendor" in box["candidate"]]
        return [(box["label"], use["state"], int(use["at"].rpartition(":")[2])) for box in rows for use in box["candidate"]["uses"]]

    return run


@pytest.mark.parametrize(
    "code",
    [
        "export function f(sub: Stripe.Subscription) { return sub.status === 'past_due' }",
        "export function f(it: Stripe.Subscription | null) { return 'past_due' === it?.status }",
        "export function f(status: Stripe.Subscription.Status) { switch (status) { case 'past_due': return 1 } }",
        "export async function f() { const newSubscription = await get(); return newSubscription.status !== 'past_due' }",
        "export function f({ subscription }: Options) { return subscription.status === 'past_due' }",
        "export function f(e) { return ['past_due'].includes(e.data.subscription.status) }",
        "export function f(subscription) { return match(subscription.status).with('past_due', () => 1).otherwise(() => 2) }",
        "const LATE: Stripe.Subscription.Status[] = ['past_due']",
        "const LATE = new Set<Stripe.Subscription.Status>(['past_due'])",
    ],
)
def test_it_sees_a_state_that_the_code_asks_for(asked, code):
    assert asked(IMPORT + code) == [("Stripe Subscription", "past_due", 2)]


@pytest.mark.parametrize(
    "code",
    [
        "export function f(subscription) { return subscription.status === 'past_due' }",  # has nothing to do with Stripe
        IMPORT + "export function f(subscription: Team) { return subscription.status === 'past_due' }",  # another type
        IMPORT + "export function f(subscription) { return subscription.status === 'late' }",  # no state of Stripe's
        IMPORT + "export function f(subscription) { return subscription.plan === 'active' }",
        IMPORT + "export function f(user) { return user.status === 'active' }",
        IMPORT + "export function f(subscription) { subscription.status = 'active' }",  # sets a copy
        IMPORT + "export const EVENTS = ['payment_intent.succeeded']\nexport const f = () => EVENTS",  # only named, as when a webhook is made
    ],
)
def test_it_leaves_other_values_alone(asked, code):
    assert asked(code) == []


def test_what_tests_ask_does_not_count(asked):
    assert asked(IMPORT + "export const f = (subscription) => subscription.status === 'active'", "src/a.test.ts") == []


def test_an_event_tells_a_state(asked):
    code = """export function hook(event) {
  switch (event.type) {
    case 'payment_intent.payment_failed': return again()
    case 'customer.subscription.updated': return sync()
    case 'customer.subscription.deleted': return close()
  }
}"""
    assert asked(code) == [("Stripe PaymentIntent", "requires_payment_method", 3), ("Stripe Subscription", "canceled", 5)]


def test_the_picture_says_what_the_code_names(git, write):
    write({"src/a.ts": IMPORT + "export function late(sub: Stripe.Subscription) { return sub.status === 'past_due' }"})
    graph, _ = make_map(git.root, print)
    [machine] = graph["machines"]
    boxes = {box["label"]: box for box in graph["nodes"] if box["id"].startswith(f"{machine['id']}#")}
    assert boxes["past_due"]["sub"].startswith("asked in 1 place · ")
    assert boxes["unpaid"]["sub"].startswith("not named here · ")
    [use] = boxes["past_due"]["candidate"]["uses"]
    assert use["node"].startswith("fn-")
    assert machine["functions"] == [
        {"graph": use["node"].partition("#")[0], "summary": "asks for past_due", "short": "◆ asks for past_due"}
    ]
    assert "score" not in machine


@pytest.mark.parametrize("vendor", STRIPE, ids=lambda vendor: vendor.kind)
def test_the_table_fits_together(vendor):
    leaves, comes = {start for start, _, _ in vendor.moves}, {end for _, end, _ in vendor.moves}
    assert leaves | comes == {*vendor.states, "*"}
    assert vendor.ends == set(vendor.states) - leaves
    assert set(vendor.events.values()) <= set(vendor.states)
    assert vendor.start in {None, *vendor.states}
