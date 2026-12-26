"""Which route answers when code asks for a web address."""

import pytest

SERVER = """import express from 'express'
const app = express()
app.get('/api/users', a)
app.post('/api/users', b)
app.get('/api/users/me', c)
app.get('/api/users/:id', d)
app.get('/api/teams/:team/users', e)
app.get('/api/files/*', f)
app.listen(1)
function a() {} function b() {} function c() {} function d() {} function e() {} function f() {}
"""


@pytest.fixture
def answers(git, write):
    """
    Tell which routes answer the calls of some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives the file and the name of the route for each call that has one, in order.
    """
    from whorl_core.entries.find import entries
    from whorl_core.entries.handed import handed_out
    from whorl_core.store.update import update

    def run(files):
        """
        Map the code and look up its addresses.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        list of tuple of (str, str)
            Where the route is, and its name.
        """
        write({"package.json": "{}", **files})
        db = update(git.root, print).db
        work = handed_out(db, entries(db))
        db.close()
        return [(one.picked_up[0].file, one.to) for _, handed in sorted(work.items()) for one in handed]

    return run


@pytest.mark.parametrize(
    ("code", "route"),
    [
        ("fetch('/api/users')", "GET /api/users"),
        ("fetch('/api/users', { method: 'post', body })", "POST /api/users"),
        ("fetch('/api/users', { headers })", "GET /api/users"),
        ("fetch('/api/users', { method: 'DELETE' })", None),
        ("fetch('/api/users/me')", "GET /api/users/me"),
        ("fetch(`/api/users/${id}`)", "GET /api/users/:id"),
        ("fetch('/api/users/' + id)", "GET /api/users/:id"),
        ("fetch(`/api/users?page=${page}`)", "GET /api/users"),
        ("fetch(`/api/users${query}`)", "GET /api/users"),
        ("fetch(`/api/${kind}`)", None),
        ("fetch('/api/files/a/b.png')", "GET /api/files/*"),
        ("function f() { const url = `/api/users/${id}`; return fetch(url) }", "GET /api/users/:id"),
        ("fetch(`${BASE}/api/users/me`)", "GET /api/users/me"),
        ("import { API } from './env'\nconst root = `${API}/users`\naxios.get(`${root}/me`)", "GET /api/users/me"),
        ("fetch('https://api.acme.com/api/users')", None),
        ("fetch('http://server:3000/api/users')", "GET /api/users"),
        ("fetch(`https://${host}/api/users`)", None),
        ("api.get('/teams/7/users')", "GET /api/teams/:team/users"),
        ("fetch(`${ACME}/users`)", None),
        ("api.get('/users/me')", "GET /api/users/me"),
        ("useSWR(`/api/users/${id}`, fetcher)", "GET /api/users/:id"),
        ("axios({ url: '/api/users', method: 'POST' })", "POST /api/users"),
        ("client.GET('/users/{id}', {})", "GET /api/users/:id"),
        ("router.prefetch('/api/users')", None),
        ("map.get('users')", None),
    ],
)
def test_an_address_and_its_route(answers, code, route):
    env = "export const API = '/api'\n"
    assert [name for _, name in answers({"server.ts": SERVER, "env.ts": env, "web.ts": code})] == ([route] if route else [])


def test_a_start_that_is_left_out_must_be_the_only_one(answers):
    server = SERVER.replace("/api/files/*", "/v2/users/me").replace("app.listen(1)", "app.get('/api/x', a)\napp.get('/api/y', a)")
    assert answers({"server.ts": server, "web.ts": "api.get('/users/me')"}) == []


def test_two_apps_with_the_same_route(answers):
    files = {f"{app}/{name}": text for app in ("a", "b") for name, text in (("package.json", "{}"), ("server.ts", SERVER))}
    ask = "fetch('/api/users')"
    assert answers({**files, "b/web.ts": ask, "c/package.json": "{}", "c/web.ts": ask}) == [("b/server.ts", "GET /api/users")]


def test_a_route_that_is_set_up_asks_for_nothing(answers):
    assert answers({"server.ts": SERVER}) == []


def test_a_setting_in_front_of_a_route(answers):
    server = SERVER.replace("'/api/users'", "`/${process.env.PREFIX}v1/users`").replace("'/api/users/me'", "`/${ROOT}`")
    files = {"server.ts": server.replace("process.env.PREFIX", "PREFIX")}
    assert answers({**files, "web.ts": "fetch('/v1/users')"}) == [("server.ts", "GET /${PREFIX}v1/users")]
    assert answers({**files, "web.ts": "fetch('/webhooks')"}) == []
