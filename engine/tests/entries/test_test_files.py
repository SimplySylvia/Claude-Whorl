"""Which files only run while the app is tested."""

import pytest

from whorl_core.entries.find import TESTS


@pytest.mark.parametrize(
    ("file", "is_test"),
    [
        ("src/pay.test.ts", True),
        ("src/mail.int-spec.ts", True),
        ("src/__mocks__/mail.ts", True),
        ("src/inspect.ts", False),
        ("src/test-results.ts", False),
        ("src/latest.ts", False),
    ],
)
def test_the_name_or_the_folder_says_it(file, is_test):
    assert bool(TESTS.search(file)) == is_test
