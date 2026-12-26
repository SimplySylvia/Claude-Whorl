"""What a flow of a Python app says about its database and its replies."""

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.facts import extract
from whorl_core.flows import python as replies
from whorl_core.store.update import update


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("raise HTTPException(status_code=404, detail='x')", ["throw 404"]),
        ("raise HTTPException(409, 'x')", ["throw 409"]),
        ("raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)", ["throw 403"]),
        ("raise HTTPException(HTTPStatus.CONFLICT.value)", ["throw 409"]),
        ("if not a: raise Http404('x')", ["throw 404 if not a"]),
        ("if a: pass\n  else: abort(404)", ["throw 404 if "]),
        ("raise OutOfStock(3)", ["throw "]),
        ("return JSONResponse({}, status_code=202)", ["reply 202"]),
        ("return jsonify(error='x'), 422", ["reply 422"]),
        ("return jsonify(error='x'),", ["reply "]),
        ("return HttpResponseNotFound()", ["reply 404"]),
        ("return render(request, 'a.html')", ["reply "]),
        ("return redirect('/a')", ["redirect "]),
        ("return load(a)", []),
        ("response = Response()", []),
        ("try: a()\n  except B:\n    log()\n    raise C()", ["throw  if catch", "rescue "]),
    ],
)
def test_replies_of_python_code(code, found):
    clues = [clue["data"] for clue in extract(f"def f():\n  {code}".encode(), "py", {"replies": replies.look})["clues"]]
    assert [f"{one['does']} {one['status']}" + (f" if {one['when']}" if "when" in one else "") for one in clues] == found


@pytest.mark.parametrize(
    ("code", "waits"),
    [
        ("session.execute(q)", True),
        ("self.db.query(Order)", True),
        ("Order.objects.filter(a=1)", True),
        ("order.save(update_fields=['a'])", True),
        ("picture.save('a.png')", False),
        ("session.get(Order, id)", True),
        ("session.get('user')", False),
        ("requests.post(url)", True),
        ("stripe.Charge.create(a=1)", True),
        ("total(rows)", False),
    ],
)
def test_calls_that_hold_the_code_up(code, waits):
    call = extract(code.encode(), "py")["functions"]["<file>"]["calls"][0]
    assert call["await"] is waits


def test_a_flow_of_fastapi_tells_its_steps_and_ends(git, write):
    write({
        "tasks.py": "from celery import shared_task\n@shared_task\ndef send(id): pass",
        "main.py": "from tasks import send\napp = FastAPI()\n@app.get('/orders/{id}')\ndef read(id, session):\n"
        "  order = session.get(Order, id)\n  if not order:\n    raise HTTPException(status_code=404)\n  send.delay(id)\n  return order",
    })  # fmt: skip
    db = update(git.root, print).db
    graph = build_graph(db, git.root)
    db.close()
    picture = next(one["id"] for one in graph["graphs"] if one["title"] == "GET /orders/{id}")
    labels = [box["label"] for box in graph["nodes"] if box["id"].startswith(f"{picture}#")]
    assert labels[:2] == ["GET /orders/{id}", "session.get"] and {"send.delay", "Reply 404", "Reply"} <= set(labels)
    assert any(wire["kind"] == "emits" and wire.get("topic") == "send" for wire in graph["edges"])
