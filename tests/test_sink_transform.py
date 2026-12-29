import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow


def run(transform):
    Flow.model_validate_yaml(f"source: {{text: [a, b]}}\ntransform:\n{transform}\nsink: {{stdout: }}\n").run()


def test_writes_and_passes_records_on(tmp_path, capsys):
    out = tmp_path / "mid.txt"
    run(f"  - sink: {{file: {out}}}\n  - render: '{{{{ content }}}}!'")
    assert out.read_text() == "a\nb\n"
    assert capsys.readouterr().out == "a!\nb!\n"


@pytest.mark.parametrize("sinks", ["{{file: {0}, stdout: }}", "[{{file: {0}}}, {{stdout: }}]"])
def test_multiple_sinks(tmp_path, capsys, sinks):
    out = tmp_path / "mid.txt"
    run(f"  - sink: {sinks.format(out)}")
    assert out.read_text() == "a\nb\n"
    assert capsys.readouterr().out == "a\na\nb\nb\n"


def test_meta(capsys):
    run("  - keep: k\n  - sink: {stdout: {meta: true}}\n  - limit: 1")
    assert capsys.readouterr().out == '{"k": "a", "content": "a"}\na\n'


def test_flushed_when_a_later_limit_stops_early(tmp_path):
    out = tmp_path / "mid.txt"
    run(f"  - sink: {{file: {out}}}\n  - limit: 1")
    assert out.read_text() == "a\n"


def test_rejects_non_sinks():
    with pytest.raises(ValidationError):
        run("  - sink: {grep: x}")


@pytest.mark.parametrize("count, final", [(0, ""), (1, "a\n"), (5, "a\nb\n")])
def test_drain_writes_everything_before_a_limit(tmp_path, capsys, count, final):
    out = tmp_path / "mid.txt"
    run(f"  - sink: {{file: {out}}}\n  - limit: {{count: {count}, drain: true}}")
    assert out.read_text() == "a\nb\n"
    assert capsys.readouterr().out == final
