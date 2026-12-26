"""Words are measured and broken into lines without losing any of them."""

import pytest

from whorl_core.draw.text import plain, width, wrap


def test_a_line_breaks_at_a_space():
    lines = wrap("one step either side of it", 14, 100)
    assert " ".join(lines) == "one step either side of it" and len(lines) > 1
    assert all(width(line, 14) <= 100 for line in lines)


@pytest.mark.parametrize("name", ["src/services/exchange-rate-data.service.ts", "getServerGraphqlClient()", "x" * 90])
def test_a_name_is_never_cut_off(name):
    lines = wrap(name, 11, 120, "mono")
    assert "".join(lines) == name and all(width(line, 11, "mono") <= 120 for line in lines)


def test_a_name_goes_on_where_a_new_word_begins():
    assert wrap("calculateAccountBalanceUpdate", 14, 124, "600") == ["calculateAccount", "BalanceUpdate"]


def test_what_the_fonts_do_not_have_is_told():
    assert plain("pay 你好") == "pay ??"


def test_no_words_are_one_empty_line():
    assert wrap("", 11, 100) in ([], [""])
