"""The States view lists what acts as a state, says why, and leaves out what only looks like one."""

import json

import pytest

from whorl_core.__main__ import main
from whorl_core.mapfile.load import load

ORDERS = """
export interface Order { id: string; status: "new" | "paid" | "sent"; note: string }
export function pay(order: Order) {
  if (order.status === "new") order.status = "paid"
}
export function send(order: Order) {
  if (order.status !== "paid") return
  order.status = "sent"
}
"""

PANEL = """
export function Panel() {
  const [step, setStep] = useState<"form" | "busy" | "done">("form")
  const [query, setQuery] = useState("")
  const save = async () => {
    setStep("busy")
    await post()
    setStep("done")
  }
  const search = (text: string) => setQuery(text)
  if (step === "busy") return <Spinner />
  return step === "done" ? <Done /> : <Form onSave={save} onSearch={search} />
}
"""


@pytest.fixture
def states(git, write):
    """
    Export some code and read the States view.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes a file's code. Gives the boxes by label.
    """

    def run(code):
        """
        Export a repo with one file.

        Parameters
        ----------
        code : str
            What is in the file.

        Returns
        -------
        dict of str to dict
            The boxes of the view, by label.
        """
        write({"src/app.tsx": code})
        assert main(["export", str(git.root)]) == 0
        graph, _, checked = load(git.root / ".whorl")
        assert [problems for _, problems in checked] == [[], []]
        return {box["label"]: box for box in graph["nodes"] if box["id"].startswith("sm-index")}

    return run


def test_a_status_field_is_listed_with_every_place_that_uses_it(states):
    found = states(ORDERS)
    assert list(found) == ["Order.status"]
    order = found["Order.status"]
    assert order["sub"] == "field · 3 names · score 9"
    assert "tags" not in order
    candidate = order["candidate"]
    assert candidate["why"] == (
        "a type with 3 names +3 · 2 names set +2 · 2 comparisons +2 · set in 2 functions +1 · named like a status +1"
    )
    assert candidate["states"] == ["new", "paid", "sent"]
    assert [(use["at"], use["does"], use["state"]) for use in candidate["uses"]] == [
        ("src/app.tsx:4", "compares", "new"),
        ("src/app.tsx:4", "sets", "paid"),
        ("src/app.tsx:7", "compares", "paid"),
        ("src/app.tsx:8", "sets", "sent"),
    ]
    assert all(use["node"].startswith("fn-") for use in candidate["uses"])


def test_a_react_state_is_followed_through_what_sets_it(states):
    found = states(PANEL)
    assert list(found) == ["Panel step"]
    uses = [(use["does"], use["state"]) for use in found["Panel step"]["candidate"]["uses"]]
    assert sorted(uses) == [("compares", "busy"), ("compares", "done"), ("sets", "busy"), ("sets", "done"), ("sets", "form")]


def test_flags_that_are_set_together_are_one_machine(states):
    found = states("""
export function Page() {
  const [isOpen, setOpen] = useState(false)
  const [isBusy, setBusy] = useState(false)
  const start = () => { setOpen(true); setBusy(true) }
  const stop = () => { setOpen(false); setBusy(false) }
  return <Go onStart={start} onStop={stop} />
}
""")
    assert found["Page flags"]["candidate"]["states"] == ["isOpen", "isBusy"]
    assert [use["state"] for use in found["Page flags"]["candidate"]["uses"]] == ["isOpen on, isBusy on", "isOpen off, isBusy off"]


def test_a_status_that_nothing_sets_is_only_possible(states):
    order = states(ORDERS.replace("order.status = ", "order.note = "))["Order.status"]
    assert order["tags"] == ["possible"]
    assert order["candidate"]["score"] == 4


@pytest.mark.parametrize(
    "code",
    [
        # what a component is handed
        'interface ButtonProps { variant: "big" | "small" }\n'
        'export function Button(props: ButtonProps) { return props.variant === "big" || props.variant === "small" }',
        # a variable that only one function sees
        'export function pick(n: number) { let size: "s" | "l" = "s"; if (n > 3) size = "l"; return size === "l" }',
        # any text at all
        "export function Search() { const [text, setText] = useState('') ; return <Box on={setText} value={text} /> }",
    ],
)
def test_what_only_looks_like_a_state_is_left_out(states, code):
    assert states(code) == {}


def test_a_value_read_from_something_else_is_not_a_name(states):
    code = PANEL.replace('setStep("done")', "setStep(tab.key)")
    candidate = states(code)["Panel step"]["candidate"]
    assert candidate["states"] == ["form", "busy", "done"]
    assert [use for use in candidate["uses"] if "state" not in use][0]["does"] == "sets"


def test_a_long_list_goes_on_behind_a_box(states, git):
    states("\n".join(PANEL.replace("Panel", f"Panel{at}") for at in range(45)))
    graph = json.loads((git.root / ".whorl" / "graph.json").read_text())
    sheets = [picture for picture in graph["graphs"] if picture["kind"] == "states-index"]
    assert [sheet["id"] for sheet in sheets] == ["sm-index", "sm-index~2"]
    [more] = [box for box in graph["nodes"] if box["label"] == "6 more"]
    assert (more["kind"], more["opens"]) == ("state", ["sm-index~2"])
