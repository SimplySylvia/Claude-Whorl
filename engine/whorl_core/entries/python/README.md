# python: where work enters a Python app

| File | What it does |
| --- | --- |
| [`look.py`](look.py) | Notes, while a file is read, what may let work in |
| [`web.py`](web.py) | FastAPI, Flask and others that set up a route with a decorator or a call, and which router is put on which |
| [`django.py`](django.py) | Django: the lists in `urls.py`, and the views of Django REST framework |
| [`tasks.py`](tasks.py) | Celery, Dramatiq and Huey: tasks, what runs at set times, and the calls that hand out a task |
| [`asks.py`](asks.py) | The calls that ask for a web address, with `requests`, `httpx` or a client of the app's own |
| [`values.py`](values.py) | What a call is given, and which text a name stands for |

What is noted has the same shape as in TypeScript code ([the README above](../README.md)), so [`../find.py`](../find.py) lists the entries of both.

**A router** is anything made by `FastAPI`, `APIRouter`, `Flask`, `Blueprint` and a few others, also a class of the app's own with such a name.
Its `prefix`, and the one it is put at, start every path on it. In Flask the path given to `register_blueprint` takes the place of the
blueprint's own.

**A path that comes from the settings**, such as `prefix=settings.API_V1_STR`, is looked up when a class of settings in the repo gives it a text.
Else it shows as code, `${settings.BASE_PATH}`.

**Django's `urlpatterns`** counts as a router, and `include("orders.urls")` puts the list of that file on it. A pattern is written as a path:
`^orders/(?P<id>\d+)/$` is `/orders/<id>`. A view that is a class gives a route for each web method it has code for in the repo. A view set
that is given to `router.register` does the same for `list`, `create`, `retrieve`, `update`, `partial_update` and `destroy`.

**A task** is a queue of its own, named as the code names it, or after its function. `send_receipt.delay(…)` leads to that function, also when another
file has a task with the same name. What runs at set times is read from Celery beat's plan, `add_periodic_task`, and APScheduler.

**What is left out:** `Depends(…)`, which FastAPI runs before the handler; routes that a loop or a helper of the app sets up; `@action` in a view set, and the methods
it only inherits from a package; Flask-AppBuilder's `@expose`; GraphQL; Django's signals and commands; RQ and arq workers.
