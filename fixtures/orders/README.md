# orders: a small shop in Python

The tests map this repo of two apps and compare what comes out with what is written here. Nothing in it runs. A comment `# WH###` ends
each line that has a finding, and every other line must have none.

| Path | What it holds |
| --- | --- |
| [`compose.yml`](compose.yml) | Where the two apps, the database and Redis run |
| [`api/`](api/) | A FastAPI app with SQLAlchemy, and the Celery tasks it hands work to |
| [`admin/`](admin/) | A Django app that calls the first one |
