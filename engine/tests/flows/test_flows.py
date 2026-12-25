"""What is on the picture of a flow, and the lists that lead to it."""

import pytest

EXPRESS = "import express from 'express'\nimport { prisma } from './db'\nimport { Queue } from 'bullmq'\nconst app = express()\n"
"""The start of a small app."""


@pytest.fixture
def pictures(git, write):
    """
    Draw the flows of some code.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds, by path. Gives the whole map, as graph.json holds it.
    """
    from whorl_core.export.graph import build_graph
    from whorl_core.store.update import update

    def run(files):
        """
        Map the code and draw it.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        dict
            The map.
        """
        write({"package.json": '{"name": "shop"}', **files})
        db = update(git.root, print).db
        graph = build_graph(db, git.root)
        db.close()
        return graph

    return run


@pytest.fixture
def story(pictures):
    """
    Tell the one flow of an Express app in words.

    Parameters
    ----------
    pictures : collections.abc.Callable
        Draws the flows.

    Returns
    -------
    collections.abc.Callable
        Takes the code after the app is made. Gives the labels in the order of the code, those of ends in brackets and with their
        reason.
    """

    def run(code):
        """
        Draw the flow and read its boxes.

        Parameters
        ----------
        code : str
            The code.

        Returns
        -------
        list of str
            The boxes.
        """
        graph = pictures({"app.ts": EXPRESS + code})
        [flow] = [one for one in graph["graphs"] if one["kind"] == "flow"]
        return [told(node) for node in inside(graph, flow["id"])]

    return run


def inside(graph, picture):
    """
    List the boxes on a picture.

    Parameters
    ----------
    graph : dict
        The map.
    picture : str
        The picture's id.

    Returns
    -------
    list of dict
        Its boxes.
    """
    return [node for node in graph["nodes"] if node["id"].startswith(f"{picture}#")]


def told(node):
    """
    Tell a box in words.

    Parameters
    ----------
    node : dict
        The box.

    Returns
    -------
    str
        Its label, and for an end its reason, in brackets.
    """
    if "exit" not in node.get("tags", ()):
        return node["label"]
    why = node.get("sub", "").rpartition(" · ")[0]
    return f"({node['label']}{', ' + why if why else ''})"


@pytest.mark.parametrize(
    ("body", "boxes"),
    [
        ("const a = clean(req.body); await prisma.user.create({ data: a }); res.json(a)", ["prisma.user.create", "(Reply)"]),
        ("const all = await prisma.user.findMany(); res.status(201).json(all.map(x => x))", ["prisma.user.findMany", "(Reply 201)"]),
        ("if (!req.user) return res.status(401).end()\nawait fetch(URL); res.send('x')", ["(Reply 401, if !req.user)", "fetch", "(Reply)"]),
        ("await fetch(URL).catch(() => fetch(OTHER)); res.send('x')", ["fetch", "(Reply)"]),
        (
            "try { await fetch(A) }\ncatch (e) { await fetch(B); res.sendStatus(500) }\nres.send('x')",
            ["fetch", "(Reply 500, when something fails)", "(Reply)"],
        ),
        ("const b = await req.json(); res.redirect('/home')", ["(Redirect)"]),
        ("await jobs.sendQueue.add('a', {}); res.end()", ["jobs.sendQueue.add", "(Reply)"]),
        ("await fetch(A)\nawait fetch(B)\nres.end()", ["fetch", "(Reply)"]),
        ("for (const id of ids) { await prisma.user.delete({ id }) }\nres.end()", ["for id of ids", "prisma.user.delete", "(Reply)"]),
        ("for (const id of ids) { clean(id) }\nres.end()", ["(Reply)"]),
        ("return answer(res)", ["(Reply 204)"]),
        ("return prisma.overview(req)", ["prisma.overview", "(Reply)"]),
    ],
)  # fmt: skip
def test_only_the_steps_that_matter(story, body, boxes):
    helpers = "function clean(x) { return x.trim() }\nfunction answer(res) { res.status(204).end() }\n"
    assert story(f"{helpers}app.get('/a', async (req, res) => {{\n{body}\n}})") == ["GET /a", *boxes]


def test_a_handler_with_few_steps_tells_those_of_what_it_calls(pictures):
    code = """
async function save(order) {
  if (!order.id) throw new NotFoundException('none')
  await prisma.order.create({ data: order })
  await prisma.stock.update({ id: 1 })
  await mailQueue.add('receipt', order)
}
app.post('/orders', async (req, res) => { await save(req.body); res.status(201).end() })
"""
    graph = pictures({"app.ts": EXPRESS + code})
    [flow] = [one for one in graph["graphs"] if one["kind"] == "flow"]
    boxes = inside(graph, flow["id"])
    steps = ["prisma.order.create", "prisma.stock.update", "mailQueue.add"]
    assert [told(node) for node in boxes] == [
        "POST /orders", "(Reply 404, if !order.id)", *steps, "(Reply 201)",
    ]  # fmt: skip
    [frame] = flow["regions"]
    assert (frame["title"], frame["nodes"]) == ("save()", [node["id"] for node in boxes if node["label"] in steps])
    assert flow["seed"] == "app.ts:12"


def test_a_long_flow_goes_on_below(pictures):
    calls = "\n".join(f"await prisma.t{number}.create({{}})" for number in range(12))
    code = f"app.get('/a', async (req, res) => {{\nif (!x) return res.sendStatus(400)\n{calls}\nres.end() }})"
    graph = pictures({"app.ts": EXPRESS + code})
    [flow] = [one for one in graph["graphs"] if one["kind"] == "flow"]
    assert flow["note"] == "4 smaller steps not drawn"
    places = [(node["pos"]["x"], node["pos"]["y"]) for node in inside(graph, flow["id"])]
    # The first row is two high, because an end hangs below its first box.
    assert places == [(0, 0), (0, 1), (1, 0), (2, 0), (3, 0), (4, 0), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2)]


@pytest.mark.parametrize(
    "start",
    [
        "new Worker('q', async () => {{ await work() }})",
        "app.get('/a', async (req, res) => {{ await work(); res.end() }})",
    ],
)
def test_the_last_box_is_never_on_a_line_of_its_own(pictures, start):
    count = 5 if "Worker" in start else 4
    calls = "; ".join(f"await prisma.t{number}.create({{}})" for number in range(count))
    code = f"import {{ Worker }} from 'bullmq'\nasync function work() {{ {calls} }}\n{start.format()}"
    graph = pictures({"app.ts": EXPRESS.replace("import { Queue } from 'bullmq'\n", "") + code})
    [flow] = [one for one in graph["graphs"] if one["kind"] == "flow"]
    boxes = inside(graph, flow["id"])
    assert [(node["pos"]["x"], node["pos"]["y"]) for node in boxes] == [(column, 0) for column in range(6)]
    [frame] = flow["regions"]
    assert len(frame["nodes"]) == count


def test_a_loop_has_a_wire_back_to_its_start(pictures):
    loop = "for (const id of ids) { await prisma.a.delete(id); await prisma.b.delete(id) }"
    code = f"app.get('/a', async (req, res) => {{ {loop}\nres.end() }})"
    graph = pictures({"app.ts": EXPRESS + code})
    [flow] = [one["id"] for one in graph["graphs"] if one["kind"] == "flow"]
    [back] = [edge for edge in graph["edges"] if edge["kind"] == "back" and edge["from"].startswith(flow)]
    names = {node["id"]: node["label"] for node in graph["nodes"]}
    assert (names[back["from"]], names[back["to"]], back["label"]) == ("prisma.b.delete", "for id of ids", "next one")


def test_what_runs_first_comes_first(story):
    code = "".join(f"function check{number}(req, res, next) {{ next() }}\n" for number in range(5))
    boxes = story(f"{code}app.get('/a', check0, check1, check2, check3, check4, (req, res) => res.end())")
    assert boxes == ["GET /a", "check0()", "check1()", "check2()", "(Reply)"]


def test_a_choice_of_many_functions_is_not_told_as_one_story(pictures):
    handlers = "".join(f"async function f{number}() {{ await prisma.t{number}.create({{}}) }}\n" for number in range(8))
    names = ", ".join(f"f{number}" for number in range(8))
    graph = pictures({"app/api/x/route.ts": f"{handlers}export const GET = serve({{ all: [{names}] }})"})
    [flow] = [one for one in graph["graphs"] if one["kind"] == "flow"]
    assert flow["note"] == "runs one of 8 functions"
    assert [node["label"] for node in inside(graph, flow["id"])] == ["GET /api/x", *(f"f{number}()" for number in range(6))]


def test_the_front_page_leads_to_every_flow(pictures):
    code = """
import { Worker } from 'bullmq'
import cron from 'node-cron'
new Worker('mails', async (job) => { await fetch(job.data) })
cron.schedule('0 3 * * *', async () => { await prisma.log.deleteMany() })
app.get('/api/users', (req, res) => res.end())
app.get('/api/users/:id', (req, res) => res.end())
app.post('/api/orders', (req, res) => res.end())
"""
    graph = pictures({"app.ts": EXPRESS + code, "lib/a.ts": "export function a() {}", "web/b.ts": "export function b() {}"})
    front = graph["graphs"][0]["id"]
    top = [node for node in inside(graph, front) if node["pos"]["y"] == 0]
    assert [(node["label"], node["sub"]) for node in top] == [
        ("Web routes", "3 routes"), ("Queue workers", "1 worker"), ("Timed jobs", "1 job"),
    ]  # fmt: skip
    assert [node["label"] for node in inside(graph, "routes")] == ["/users", "POST /orders"]
    [routes] = [one for one in graph["graphs"] if one["id"] == "routes"]
    assert routes["note"] == "all start with /api"
    reached, waiting = set(), [front]
    while waiting:
        picture = waiting.pop()
        reached.add(picture)
        waiting += [to for node in inside(graph, picture) for to in node.get("opens", ()) if to not in reached]
    flows = {one["title"]: one["id"] for one in graph["graphs"] if one["kind"] == "flow"}
    assert set(flows) == {"GET /api/users", "GET /api/users/:id", "POST /api/orders", "mails", "schedule · 0 3 * * *"}
    assert set(flows.values()) <= reached


def test_a_repo_with_no_way_in_has_no_lists(pictures):
    graph = pictures({"a.ts": "export function a() {}"})
    assert not [one for one in graph["graphs"] if one["kind"].startswith("flow")]
    assert not [node for node in graph["nodes"] if node["kind"] == "flow"]


BULL = {
    "queue.ts": "import Queue from 'bull'\nexport const mails = new Queue('mails')\n",
    "app.ts": "import express from 'express'\nimport { mails } from './queue'\nconst app = express()\n"
    "app.post('/join', async (req, res) => { await mails.add('welcome', {}); res.end() })\n",
}
"""A route that puts a job in a queue."""


def handed(graph):
    """
    List the wires from work to what picks it up.

    Parameters
    ----------
    graph : dict
        The map.

    Returns
    -------
    list of tuple of (str, str, str)
        The label of the step, the queue, and the label of the other box.
    """
    names = {node["id"]: node["label"] for node in graph["nodes"]}
    wires = [edge for edge in graph["edges"] if edge["kind"] == "emits" and edge["from"].startswith("flow-")]
    return [(names[edge["from"]], edge["topic"], names[edge["to"]]) for edge in wires]


def test_a_step_leads_to_the_worker(pictures):
    work = "import { mails } from './queue'\nmails.process('welcome', async () => { await fetch(A) })\nmails.process('bye', () => {})\n"
    graph = pictures({**BULL, "work.ts": work})
    assert handed(graph) == [("mails.add", "mails", "welcome")]
    [box] = [node for node in graph["nodes"] if node["id"].startswith("flow-") and node["label"] == "welcome"]
    [flow] = [one for one in graph["graphs"] if one["title"] == "mails · welcome"]
    assert box["opens"] == [flow["id"]]
    [step] = [node for node in graph["nodes"] if node["id"].startswith("flow-") and node["label"] == "mails.add"]
    assert (step["sub"], step["tags"]) == ("mails · welcome", ["emit"])


def test_many_workers_share_a_box(pictures):
    code = BULL["app.ts"].replace("'welcome'", "req.body.kind")
    work = "import { mails } from './queue'\n" + "".join(f"mails.process('{name}', () => {{}})\n" for name in "abc")
    graph = pictures({**BULL, "app.ts": code, "work.ts": work})
    assert handed(graph) == [("mails.add", "mails", "One of 3 workers")]
    [box] = [node for node in graph["nodes"] if node["label"] == "One of 3 workers"]
    assert (box["sub"], len(box["opens"])) == ("a, b, c", 3)


def test_a_worker_that_hands_work_to_itself_has_a_wire_back(pictures):
    work = "import { mails } from './queue'\nmails.process(async () => { await fetch(A); await mails.add({}) })\n"
    assert handed(pictures({"queue.ts": BULL["queue.ts"], "work.ts": work})) == [("mails.add", "mails", "mails")]


def test_the_same_work_twice_in_a_row_is_one_step(pictures):
    code = BULL["app.ts"].replace("await mails.add('welcome', {});", "await mails.add('a', 1)\nawait mails.add('a', 2)\nawait mails.add('b', 3)\n")
    graph = pictures({**BULL, "app.ts": code})
    steps = [node["sub"] for node in graph["nodes"] if node["id"].startswith("flow-") and node["label"] == "mails.add"]
    assert steps == ["mails · a", "mails · b"]
    assert handed(graph) == []


def test_a_call_for_an_address_leads_to_its_route(pictures):
    app = "import express from 'express'\nconst app = express()\napp.get('/api/a', async (req, res) => { res.json(1) })\n"
    more = "app.post('/api/b', async (req, res) => { await fetch(`${HOST}/api/a`); res.end() })\n"
    page = "import { api } from 'client'\nexport async function load() {\n  return api.get('/api/a')\n}\n"
    graph = pictures({"app.ts": app + more, "page.ts": page})
    ids = {one["title"]: one["id"] for one in graph["graphs"]}
    [wire] = [edge for edge in graph["edges"] if edge["kind"] == "http_call" and edge["from"].startswith("flow-")]
    boxes = {node["id"]: node for node in graph["nodes"]}
    assert boxes[wire["from"]]["sub"] == "GET /api/a"
    assert (boxes[wire["to"]]["label"], boxes[wire["to"]]["opens"]) == ("GET /api/a", [ids["GET /api/a"]])
    [call] = [box for name, box in boxes.items() if name.startswith("fn-") and box["label"] == "api.get"]
    assert call["opens"] == [ids["GET /api/a"]]
