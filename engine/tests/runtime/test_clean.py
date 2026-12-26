import pytest
from whorl_core.runtime.clean import clean_name, clean_query, name_query

QUERIES = [
    ("SELECT * FROM a WHERE b = 'ann''s' AND c = 12", "SELECT * FROM a WHERE b = ? AND c = ?"),
    ("SELECT a1, t2.b3 FROM t2 WHERE x = $1 LIMIT 5", "SELECT a1, t2.b3 FROM t2 WHERE x = ? LIMIT ?"),
    ("SELECT 1 -- for ann\nFROM a /* ann */ WHERE b=-1.5e3", "SELECT ? FROM a WHERE b=?"),
    ("SELECT a FROM b WHERE c IN (1, 2, 'ann')", "SELECT a FROM b WHERE c IN (?)"),
    ("INSERT INTO a (b, c) VALUES ($1, $2), ($3, $4)", "INSERT INTO a (b, c) VALUES (?)"),
    ('SELECT "a"."b" FROM "a" WHERE "a"."c"::text = $1', 'SELECT "a"."b" FROM "a" WHERE "a"."c"::text = ?'),
    ("SELECT $$ann$$, $x$ann's$x$ FROM a", "SELECT ?, ? FROM a"),
    ("SELECT a FROM b WHERE c = 'ann", "SELECT a FROM b WHERE c = ?"),
    ("SELECT a->>'mail' FROM b WHERE c = :id AND d = @d AND e = ?", "SELECT a->>? FROM b WHERE c = ? AND d = ? AND e = ?"),
    ("SELECT a FROM b WHERE c = '\\' AND d = 'ann'", "SELECT a FROM b WHERE c = …"),
    ("SELECT a FROM b WHERE c = X'616e6e' AND d = 0xAF", "SELECT a FROM b WHERE c = ? AND d = ?"),
]


@pytest.mark.parametrize(("query", "clean"), QUERIES)
def test_a_query_keeps_its_words_and_loses_its_values(query, clean):
    assert clean_query(query, "postgresql") == clean


def test_double_quotes_stand_around_a_value_where_the_database_allows_it():
    assert clean_query('SELECT `b` FROM a WHERE b = "ann"', "mysql") == "SELECT `b` FROM a WHERE b = ?"


@pytest.mark.parametrize(
    ("query", "name"),
    [('select "x" from "public"."Order" o', "SELECT public.Order"), ("UPDATE a SET b = ?", "UPDATE a"), ("BEGIN", "BEGIN"), ("", "")],
)
def test_a_query_is_named_by_what_it_does_and_its_first_table(query, name):
    assert name_query(query) == name


@pytest.mark.parametrize(
    ("name", "clean"),
    [
        ("priceOf", "priceOf"),
        ("load user 42", "load user ?"),
        ("mail to ann@example.com", "mail to ?"),
        ("GET /users/ann", "GET ?"),
        ("fetch https://a.b/c?d=e", "fetch ?"),
        ("job 3f2a77c0-1b1b-4c4c-9d9d-aaaaaaaaaaaa", "job ?"),
        ('say "hello ann"', "say ?"),
        ("order12345 v2", "? v2"),
    ],
)
def test_a_name_loses_what_may_be_a_value(name, clean):
    assert clean_name(name) == clean
