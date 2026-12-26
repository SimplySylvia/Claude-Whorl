import gzip
import json

import pytest
from tracing import span, write_traces
from whorl_core.runtime.otlp import NotTraces, read_spans


def test_a_span_is_read_with_its_time_and_its_facts(tmp_path):
    path = write_traces(tmp_path / "t.jsonl", span("GET", "b", "a", kind=2, ms=1.5, failed=True, http__status_code=500))
    [one] = read_spans(path)
    assert (one.id, one.parent, one.kind, one.ms, one.failed) == ("t1/b", "t1/a", "server", 1.5, True)
    assert (one.facts, one.about, one.library) == ({"http.status_code": 500}, {"service.name": "shop"}, "app")


@pytest.mark.parametrize("indent", [None, 2])
def test_one_object_over_one_or_many_lines_is_read(tmp_path, indent):
    path = tmp_path / "t.json"
    path.write_text(json.dumps(span("a", "a"), indent=indent), encoding="utf-8")
    assert [one.name for one in read_spans(path)] == ["a"]


def test_a_zipped_file_is_read(tmp_path):
    path = tmp_path / "t.json.gz"
    path.write_bytes(gzip.compress(json.dumps(span("a", "a")).encode()))
    assert [one.name for one in read_spans(path)] == ["a"]


def test_a_last_line_that_is_still_being_written_is_left_out(tmp_path):
    path = write_traces(tmp_path / "t.jsonl", span("a", "a"), span("b", "b"))
    path.write_text(path.read_text(encoding="utf-8") + '{"resourceSp', encoding="utf-8")
    assert [one.name for one in read_spans(path)] == ["a", "b"]


def test_metrics_and_logs_in_the_same_file_are_passed_over(tmp_path):
    path = write_traces(tmp_path / "t.jsonl", {"resourceMetrics": []}, span("a", "a"), {"resourceLogs": []})
    assert [one.name for one in read_spans(path)] == ["a"]


@pytest.mark.parametrize("text", ["hello\n", '{"spans": []}\n', "[1]\n", '{"resourceSpans": [1]}\n', '{"resourceSpans": []}\nhello\n{}\n'])
def test_another_kind_of_file_is_refused(tmp_path, text):
    path = tmp_path / "t.jsonl"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(NotTraces, match="isn't a file of OpenTelemetry traces"):
        list(read_spans(path))
