import pytest

from parcoblatta.flow.nodes import GroupByNode
from parcoblatta.flow.record import Record

RECORDS = [Record("a", {"k": 2}), Record("b", {"k": 1}), Record("c", {}), Record("d", {"k": 2}), Record("e", {})]


@pytest.mark.parametrize("sort, expected", [
    (False, [(2, ["a"]), (1, ["b"]), (None, ["c"]), (2, ["d"]), (None, ["e"])]),
    (True, [(1, ["b"]), (2, ["a", "d"]), (None, ["c", "e"])]),
])
def test_groups(sort, expected):
    out = list(GroupByNode(key="k", sort=sort).stream(RECORDS))
    assert [(r.meta["k"], r.content) for r in out] == expected


def test_items_has_the_meta_of_each_record():
    records = [Record("a", {"k": 1, "n": 1}), Record("b", {"k": 1, "n": 2})]
    assert list(GroupByNode(key="k").stream(records)) == [
        Record(["a", "b"], {"items": [{"k": 1, "n": 1}, {"k": 1, "n": 2}], "k": 1}),
    ]
