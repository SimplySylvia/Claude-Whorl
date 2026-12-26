import random

import pytest
from whorl_core.runtime.spread import group, percentile


def test_a_percentile_is_right_within_five_percent():
    random.seed(1)
    times = sorted(random.lognormvariate(3, 1.5) for _ in range(2000))
    spread = {}
    for ms in times:
        spread[group(ms)] = spread.get(group(ms), 0) + 1
    for share in (0.5, 0.95, 0.99):
        assert percentile(spread, share) == pytest.approx(times[int(2000 * share) - 1], rel=0.05)


def test_nothing_and_no_time_at_all_have_a_percentile_too():
    assert percentile({}, 0.95) == 0
    assert percentile({group(0): 3}, 0.95) < 0.0011
