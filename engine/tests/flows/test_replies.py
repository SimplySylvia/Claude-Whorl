"""How the code of an answer is read."""

import pytest

HTTP = "import { Hono } from 'hono'\n"


@pytest.fixture
def ends(git, write):
    """
    Read where the functions of a file answer.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes the code of a function. Gives what was noted in it, without what is empty.
    """
    from whorl_core.flows.replies import NOTED_AS
    from whorl_core.rules.clues import clues
    from whorl_core.store.update import update

    def run(body):
        """
        Map the code and list what was noted.

        Parameters
        ----------
        body : str
            What is in the function.

        Returns
        -------
        list of dict
            What was noted.
        """
        write({"package.json": "{}", "a.ts": f"{HTTP}function handle(req, res, c) {{\n{body}\n}}\n"})
        db = update(git.root, print).db
        found = [{key: value for key, value in clue.data.items() if value != ""} for clue in clues(db, NOTED_AS)]
        db.close()
        return found

    return run


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("res.json({})", {"does": "reply"}),
        ("res.status(404).json({})", {"does": "reply", "status": "404"}),
        ("res.sendStatus(204)", {"does": "reply", "status": "204"}),
        ("res.status(code).end()", {"does": "reply"}),
        ("reply.code(400).send('x')", {"does": "reply", "status": "400"}),
        ("res.redirect(301, '/a')", {"does": "redirect"}),
        ("return c.json({}, 422)", {"does": "reply", "status": "422"}),
        ("return c.notFound()", {"does": "reply", "status": "404"}),
        ("return new Response('x', { status: 503 })", {"does": "reply", "status": "503"}),
        ("return NextResponse.json({}, { status: HttpStatus.CONFLICT })", {"does": "reply", "status": "409"}),
        ("throw new Response('x', { status: 403 })", {"does": "reply", "status": "403"}),
        ("throw new ForbiddenException()", {"does": "throw", "status": "403", "error": "ForbiddenException"}),
        ("throw new HttpException('x', HttpStatus.GONE)", {"does": "throw", "status": "410", "error": "HttpException"}),
        ("throw new Error('x')", {"does": "throw", "error": "Error"}),
        ("return missing()", {"does": "ask", "call": "missing"}),
        ("if (a) res.end()", {"does": "reply", "when": "a"}),
        ("if (a) { b() } else res.end()", {"does": "reply"}),
        ("res.json()", None),
        ("other.json({})", None),
    ],
)
def test_an_answer(ends, code, found):
    assert ends(code) == ([found] if found else [])


def test_what_runs_when_something_fails_is_told_apart(ends):
    assert ends("try { a() } catch (e) { b(); res.sendStatus(500) }") == [
        {"does": "rescue"}, {"does": "reply", "status": "500", "when": "catch"},
    ]  # fmt: skip


def test_a_long_condition_is_cut(ends):
    [found] = ends(f"if ({' && '.join(['something'] * 8)}) res.end()")
    assert len(found["when"]) == 40 and found["when"].endswith("…")
