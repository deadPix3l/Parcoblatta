import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import BatchNode, GroupByNode, RepeatNode, UnbatchNode, WindowNode
from parcoblatta.flow.record import Record

RECORDS = [Record(c, {"file": f}) for c, f in [("a", 1), ("b", 1), ("c", 2)]]


def unbatch(records):
    return list(UnbatchNode().stream(records))


@pytest.mark.parametrize("node", [BatchNode(), BatchNode(size=2), GroupByNode(key="file"), WindowNode(size=3)])
def test_undoes(node):
    assert unbatch(node.stream(RECORDS)) == RECORDS


def test_batch_of_batches():
    batches = list(BatchNode(size=2).stream(RECORDS))
    assert unbatch(BatchNode().stream(batches)) == batches


def test_changed_content_and_batch_meta():
    batch = Record(["A", "B"], {"items": [{"n": 1, "all": "old"}, {"n": 2}], "all": "new"})
    assert unbatch([batch]) == [Record("A", {"n": 1, "all": "new"}), Record("B", {"n": 2, "all": "new"})]
    assert batch.meta["items"] == [{"n": 1, "all": "old"}, {"n": 2}]  # shared, so not modified


@pytest.mark.parametrize("record, error", [
    (Record(["a"], {}), "not a batch"),
    (Record("ab", {"items": [{}, {}]}), "no longer a list"),
    (Record(["a"], {"items": [{}, {}]}), "no longer a list"),
])
def test_rejects(record, error):
    with pytest.raises(ValueError, match=error):
        unbatch([record])


def test_yaml(capsys):
    Flow.model_validate_yaml("""
source: {text: [a, b]}
transform:
  - batch:
  - keep: all
  - unbatch:
  - render: "{{ content }} of {{ meta.all }}"
sink: {stdout: }
""").run()
    assert capsys.readouterr().out == "a of ['a', 'b']\nb of ['a', 'b']\n"


def test_each_round_sees_the_whole_round_before():
    node = RepeatNode.model_validate({"times": 2, "do": [
        {"render": "{{ meta.name }}({{ meta.feed | default([]) | join(' ') }})"},
        {"batch": None}, {"keep": "feed"}, {"unbatch": None},
    ]})
    out = list(node.stream(Record("", {"name": n}) for n in "xy"))
    assert [(r.content, r.meta["name"]) for r in out] == [("x(x() y())", "x"), ("y(x() y())", "y")]
