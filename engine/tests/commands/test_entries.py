"""``whorl entries``, run as a person runs it."""

from whorl_core.__main__ import main


def test_it_lists_the_routes_and_where_they_are(git, write, capsys):
    write({"package.json": "{}", "app/api/a/route.ts": "\nexport async function GET() {}\nexport { POST } from 'elsewhere'"})
    assert main(["entries", str(git.root)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "GET     /api/a  app/api/a/route.ts:2",
        "POST    /api/a  app/api/a/route.ts:3",
        "2 web routes",
        "1 of them with a handler that couldn't be followed",
    ]
