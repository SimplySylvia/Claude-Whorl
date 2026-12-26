"""Which route answers when Python code asks for a web address."""

import pytest

from whorl_core.entries.find import entries
from whorl_core.entries.handed import handed_out
from whorl_core.store.update import update

SERVER = """from fastapi import FastAPI
app = FastAPI()
@app.get("/api/users")
def a(): ...
@app.post("/api/users")
def b(): ...
@app.get("/api/users/{number}")
def c(number): ...
"""


@pytest.mark.parametrize(
    ("code", "route"),
    [
        ('requests.get("http://server:8000/api/users", timeout=5)', "GET /api/users"),
        ('requests.post("http://server/api/users", json={})', "POST /api/users"),
        ('requests.delete("http://server/api/users")', None),
        ('requests.get(f"http://server/api/users/{number}")', "GET /api/users/{number}"),
        ('requests.get("http://server/api/users/" + str(number))', "GET /api/users/{number}"),
        ('requests.get(url="http://server/api/users?page=2")', "GET /api/users"),
        ('requests.request("POST", "http://server/api/users")', "POST /api/users"),
        ('requests.get("https://api.acme.com/api/users")', None),
        ('requests.get(f"https://{host}/api/users")', None),
        ('requests.get(f"{settings.SERVER_URL}/api/users")', "GET /api/users"),
        ('requests.get(f"{settings.ACME_URL}/api/users")', None),
        ('url = f"http://server/api/users/{number}"\n  httpx.get(url)', "GET /api/users/{number}"),
        ('self.http_client.get("/api/users")', "GET /api/users"),
        ('settings.get("/api/users")', None),
    ],
)
def test_a_request_leads_to_the_route_that_answers(git, write, code, route):
    write({
        "server/requirements.txt": "fastapi",
        "server/main.py": SERVER,
        "shop/pyproject.toml": '[project]\nname = "shop"\ndependencies = ["requests"]',
        "shop/settings.py": 'class Settings:\n  SERVER_URL = "http://server:8000"\n  ACME_URL = "https://acme.com"\nsettings = Settings()',
        "shop/ask.py": f"import requests\nfrom settings import settings\ndef f(self, number, host):\n  {code}",
    })  # fmt: skip
    db = update(git.root, print).db
    work = handed_out(db, entries(db))
    db.close()
    assert [one.to for _, handed in sorted(work.items()) for one in handed] == ([route] if route else [])
