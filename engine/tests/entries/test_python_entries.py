"""Where work enters a Python app."""

import pytest

from whorl_core.entries.find import entries
from whorl_core.entries.handed import handed_out
from whorl_core.store.update import update


@pytest.fixture
def listed(git, write):
    """
    List the entries of some files.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds. Gives each entry in one line, with the functions it runs after an arrow.
    """

    def run(files):
        """
        Write the files and list the entries.

        Parameters
        ----------
        files : dict of str to str
            What each holds.

        Returns
        -------
        list of str
            One line each.
        """
        write(files)
        db = update(git.root, print).db
        names = dict(db.execute("SELECT id, name FROM nodes"))
        ways = [(one.method if one.kind == "route" else one.kind, one) for one in entries(db)]
        found = [f"{way} {one.path} > {' '.join(names[run] for run in one.runs)}" for way, one in ways]
        db.close()
        return found

    return run


HANDLER = "from fastapi import APIRouter\nrouter = APIRouter(prefix='/items')\n@router.get('/{id}')\ndef read(id): pass\n"


@pytest.mark.parametrize(
    ("files", "found"),
    [
        ({"a.py": "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/x')\nasync def f(): pass"}, ["GET /x > f"]),
        (
            {
                "app/items.py": HANDLER,
                "app/main.py": "from app import items\napp = FastAPI()\napp.include_router(items.router, prefix='/v1')",
            },
            ["GET /v1/items/{id} > read"],
        ),
        (
            {
                "app/items.py": HANDLER,
                "app/config.py": "class Settings(BaseSettings):\n  API: str = '/api'\nsettings = Settings()",
                "app/main.py": "from .config import settings\nfrom .items import router as r\n"
                "app = FastAPI()\napp.include_router(r, prefix=f'{settings.API}/v2')",
            },
            ["GET /api/v2/items/{id} > read"],
        ),
        (
            {
                "app/items.py": HANDLER,
                "app/main.py": "from .items import router\napp = FastAPI()\napp.include_router(router, prefix=env.API)",
            },
            ["GET /${env.API}/items/{id} > read"],
        ),
        ({"a.py": "app = FastAPI()\ndef f(): pass\napp.add_api_route('/x', f, methods=['PUT'])"}, ["PUT /x > f"]),
        ({"test_a.py": "app = FastAPI()\n@app.get('/x')\ndef f(): pass"}, []),
        ({"a.py": "client = Client()\n@client.get('/x')\ndef f(): pass\nclient.get('/y')"}, []),
    ],
)
def test_routes_of_fastapi(listed, files, found):
    assert listed(files) == found


def test_routes_of_flask(listed):
    files = {
        "app/__init__.py": "from flask import Flask\nfrom . import blog\ndef create_app():\n  app = Flask(__name__)\n"
        "  @app.route('/ping')\n  def ping(): pass\n  app.register_blueprint(blog.bp, url_prefix='/b')\n  return app",
        "app/blog.py": "from flask import Blueprint\nbp = Blueprint('blog', __name__, url_prefix='/blog')\n"
        "@bp.route('/<int:id>', methods=('GET', 'POST'))\ndef show(id): pass",
    }
    assert listed(files) == ["GET /b/<int:id> > show", "POST /b/<int:id> > show", "GET /ping > create_app/ping"]


DJANGO = "from django.urls import include, path, re_path\nfrom . import views\n"


@pytest.mark.parametrize(
    ("urls", "found"),
    [
        ("[path('a/', views.show)]", ["ANY /a > show"]),
        ("[path('a/', csrf_exempt(login_required(views.show)))]", ["ANY /a > show"]),
        ("[re_path(r'^a/(?P<id>[0-9]+(x|y))/$', views.show)]", ["ANY /a/<id> > show"]),
        ("[path('a/', views.Page.as_view())]", ["GET /a > Page.get", "POST /a > Page.post"]),
        ("[path('a/', views.Bare.as_view())]", ["ANY /a > "]),
        ("[path('a/', include([path('b/', views.show)]))]", ["ANY /a/b > show"]),
        ("[path('a/', include('shop.more'))]", ["ANY /a/more > show"]),
        ("[path('a/', include(router.urls))]", ["GET /a/o > OrdersView.list", "DELETE /a/o/{id} > OrdersView.destroy"]),
        ("router.urls", ["GET /o > OrdersView.list", "DELETE /o/{id} > OrdersView.destroy"]),
        ("[path('a/', views.OrdersView.as_view({'get': 'list'}))]", ["GET /a > OrdersView.list"]),
    ],
)
def test_routes_of_django(listed, urls, found):
    views = "def show(request): pass\nclass Page(View):\n  def get(self, r): pass\n  def post(self, r): pass\nclass Bare(ListView): pass\n"
    views += "class OrdersView(ViewSet):\n  def list(self, r): pass\n  def destroy(self, r): pass"
    router = "router = DefaultRouter()\nrouter.register('o', views.OrdersView)\n" if "router" in urls else ""
    more = f"{DJANGO}urlpatterns = [path('more/', views.show)]" if "shop.more" in urls else ""
    files = {"shop/__init__.py": "", "shop/urls.py": f"{DJANGO}{router}urlpatterns = {urls}", "shop/more.py": more, "shop/views.py": views}
    assert listed(files) == found


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("from celery import shared_task\n@shared_task\ndef send(): pass", ["queue send > send"]),
        ("import celery\n@app.task(name='mail.send')\ndef send(): pass", ["queue mail.send > send"]),
        ("import dramatiq\n@dramatiq.actor(queue_name='low')\ndef send(): pass", ["queue send > send"]),
        ("from invoke import task\n@task\ndef build(): pass", []),
        ("def clean(): pass\nPLAN = {'c': {'task': 'a.clean', 'schedule': crontab(hour=3)}}", ["timer crontab(hour=3) > clean"]),
        ("def clean(): pass\nscheduler.add_job(clean, 'interval', minutes=5)", ["timer interval, minutes=5 > clean"]),
        ("@scheduler.scheduled_job('cron', hour=2)\ndef clean(): pass", ["timer cron, hour=2 > clean"]),
    ],
)
def test_tasks_and_timers(listed, code, found):
    assert listed({"a.py": code}) == found


def test_a_call_leads_to_the_task_it_means(git, write):
    task = "from celery import shared_task\n@shared_task\ndef send(): pass"
    sends = "from .a import send\nfrom . import b\ndef f():\n  send.delay(1)\n  b.send.apply_async()\n  mail.send('x')"
    write({"p/__init__.py": "", "p/a.py": task, "p/b.py": task, "p/c.py": sends})
    db = update(git.root, print).db
    work = handed_out(db, entries(db))
    assert {(line, one.to, *(entry.file for entry in one.picked_up)) for (_, line, _), all in work.items() for one in all} == {
        (4, "send", "p/a.py"),
        (5, "send", "p/b.py"),
    }
    db.close()
