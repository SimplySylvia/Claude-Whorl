"""Which settings WH045 reads in the code, and whether the code can do without them."""

import pytest

from looking import saw


@pytest.mark.parametrize(("code", "use"), [
    ("ask(`https://${process.env.HOST}/today`)", "needed"),
    ("ask(process.env.HOST!)", "needed"),
    ("ask(new URL(process.env['HOST']))", "needed"),
    ("ask(process.env.HOST)", "handed"),
    ("ask(process.env.HOST as string)", "handed"),
    ("throw new HostError(`${process.env.HOST} is away`)", "handed"),
    ("this.logger.warn(`${process.env.HOST} is away`)", "handed"),
    ("ask(process.env.HOST ?? 'localhost')", "optional"),
    ("ask((process.env.HOST as string) || 'localhost')", "optional"),
    ("ask(process.env.HOST?.trim())", "optional"),
    ("if (process.env.HOST) ask()", "optional"),
    ("ask(process.env.HOST === 'here')", "optional"),
    ("ask(process.env.HOST ? 1 : 2)", "optional"),
    ("ask(!!process.env.HOST)", "optional"),
    ("const host = process.env.HOST; if (host) ask(host)", "optional"),
    ("const host = process.env.HOST; if (!host) throw new Error('HOST is missing')", "optional"),
    ("process.env.HOST = 'here'", "written"),
])  # fmt: skip
def test_it_tells_whether_the_code_can_do_without(code, use):
    assert saw("WH045", f"export function f() {{ {code} }}")[0] == {"name": "HOST", "use": use}


@pytest.mark.parametrize("code", [
    "if (!process.env.HOST) { throw new Error('HOST is missing') }",
    "const host = process.env.HOST\nif (!host) process.exit(1)",
])  # fmt: skip
def test_an_app_that_does_not_start_without_it_needs_it(code):
    assert saw("WH045", code)[0] == {"name": "HOST", "use": "needed"}


@pytest.mark.parametrize("code", ["ask(process.env)", "ask(process.env[name])", "ask(settings.env.HOST)"])
def test_it_reads_only_settings_with_a_name(code):
    assert saw("WH045", f"// process.env\nexport function f(name) {{ {code} }}") == []
