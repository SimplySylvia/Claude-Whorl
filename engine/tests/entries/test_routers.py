"""The routes of Express and Hono, and the full path of each."""

import pytest

EXPRESS = "import express, { Router } from 'express'\nconst app = express()\n"
HONO = "import { Hono } from 'hono'\n"


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("app.get('/a', (req, res) => {})", ["GET /a runs <get>"]),
        ("function auth() {}\napp.post('/a', auth, handle(async () => {}))", ["POST /a runs <handle> after auth"]),
        ("function list() {}\nfunction add() {}\napp.route('/a').get(list).post(add)", ["GET /a runs list", "POST /a runs add"]),
        ("function a() {}\napp.all(['/a', '/b'], a)", ["ANY /a runs a", "ANY /b runs a"]),
        ("function a() {}\nconst r = Router()\nr.get('/', a)\napp.use('/r', check, r)", ["GET /r runs a"]),
        ("function a() {}\nconst r = Router()\nr.get('/a', a)\napp.use(r)", ["GET /a runs a"]),
        ("class C { static show = safe(async () => {}) }\napp.get('/a', C.show)", ["GET /a runs C.show"]),
        ("class C { show() {} }\nconst c = new C()\napp.get('/a', c.show.bind(c))", ["GET /a runs "]),
        ("app.get(`${BASE}/a`, () => {})", ["GET /${BASE}/a runs <get>"]),
        ("function add(app: express.Application) { app.get('/a', () => {}) }", ["GET /a runs add/<get>"]),
        ("function add(r: Router) { r.get('/a', () => {}) }\nadd(app)\napp.use(json())", ["GET /a runs add/<get>"]),
        ("app.get('env')\nconst c = new Map()\nc.get('/a', () => {})", []),
        ("const a = Router()\na.use('/x', a)\na.get('/a', () => {})", ["GET /a runs <get>"]),
    ],
)
def test_express(listed, code, found):
    assert listed({"index.ts": EXPRESS + code}) == found


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (
            "const app = new Hono<Env>().use(log).get('/a', (c) => c.text('')).delete('/a', async (c) => {})",
            ["DELETE /a runs <delete>", "GET /a runs <get>"],
        ),
        ("export default new Hono().basePath('/v1').get('/a', () => {})", ["GET /v1/a runs <get>"]),
        ("const app = new Hono()\napp.on(['GET', 'PUT'], '/a', () => {})", ["GET /a runs <on>", "PUT /a runs <on>"]),
        ("const sub = new Hono().get('/', () => {})\nconst app = new Hono().route('/s', sub)", ["GET /s runs <get>"]),
    ],
)
def test_hono(listed, code, found):
    assert listed({"index.ts": HONO + code}) == found


def test_paths_are_joined_through_other_files(listed):
    files = {
        "app.ts": EXPRESS + "import api from './api'\nimport { mount } from './mount'\napp.use('/api', api)\nmount(app)\nexport { app }",
        "api.ts": "import { Router } from 'express'\n"
        "import { users } from './users'\nconst r = Router()\nr.use('/users', users())\nexport default r",
        "users.ts": "import { Router } from 'express'\n"
        "export function users() {\n  const r = Router()\n  r.get('/:id', show)\n  return r\n}\nfunction show() {}",
        "mount.ts": "import type { Express } from 'express'\nexport function mount(app: Express) { app.get('/m', () => {}) }",
        "late.ts": "import { app } from './app'\napp.get('/late', () => {})",
        "app.test.ts": EXPRESS + "app.get('/test', () => {})",
    }
    assert listed(files) == ["GET /api/users/:id runs show", "GET /late runs <get>", "GET /m runs mount/<get>"]


def test_a_router_made_by_a_function_takes_others(listed):
    files = {
        "app.ts": HONO + "export function createApp() {\n  const app = new Hono()\n  app.get('/ok', () => {})\n  return app\n}",
        "hook.ts": HONO + "export const hook = () => new Hono().post('/:token', () => {})",
        "index.ts": "import { createApp } from './app'\nimport { hook } from './hook'\nconst app = createApp()\napp.route('/hook', hook())",
    }
    assert listed(files) == ["POST /hook/:token runs hook/<post>", "GET /ok runs createApp/<get>"]


def test_a_router_put_in_two_places_gives_two_routes(listed):
    code = "const r = Router()\nr.get('/a', () => {})\napp.use('/v1', r)\napp.use('/v2', r)"
    assert listed({"index.ts": EXPRESS + code}) == ["GET /v1/a runs <get>", "GET /v2/a runs <get>"]
