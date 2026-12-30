import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import KeepNode
from parcoblatta.flow.record import Record


def test_saves_content_in_meta():
    assert list(KeepNode(name="x").stream([Record("a", {"file": "a.py"})])) == [
        Record("a", {"file": "a.py", "x": "a"}),
    ]


def test_does_not_change_records_sharing_the_same_meta():
    meta = {"file": "a.py"}
    out = list(KeepNode(name="x").stream([Record("a", meta), Record("b", meta)]))
    assert [r.meta["x"] for r in out] == ["a", "b"]
    assert meta == {"file": "a.py"}


def test_overwrites_existing_name():
    assert next(KeepNode(name="x").stream([Record("new", {"x": "old"})])).meta == {"x": "new"}


def test_rejects_content():
    with pytest.raises(ValidationError, match="reserved"):
        KeepNode(name="content")


def test_kept_values_reach_later_steps(capsys):
    Flow.model_validate_yaml("""
source: {text: "def f(): pass"}
transform:
  - treesitter: (function_definition) @f
  - keep: match
  - render: "review {{ content.text }}"
  - keep: prompt
  - subprocess: tr a-z A-Z
  - render: "{{ meta.match.start.row }} | {{ meta.prompt }} | {{ content }}"
sink: {stdout: }
""").run()
    assert capsys.readouterr().out == "1 | review def f(): pass | REVIEW DEF F(): PASS\n"


def test_kept_values_survive_batch(capsys):
    Flow.model_validate_yaml("""
source: {text: [a, b]}
transform:
  - keep: before
  - subprocess: tr a-z A-Z
  - batch:
  - render: "{% for m in meta['items'] %}{{ m.before }}{{ content[loop.index0] }} {% endfor %}"
sink: {stdout: }
""").run()
    assert capsys.readouterr().out == "aA bB \n"


def test_drop_and_restore_shorthand(capsys):
    Flow.model_validate_yaml(
        "source: {text: a}\ntransform:\n  - keep: old\n  - render: b\n  - restore: old\n  - drop: old\n"
        "sink: {stdout: {meta: true}}\n"
    ).run()
    assert capsys.readouterr().out == '{"content": "a"}\n'
