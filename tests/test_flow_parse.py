import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from parcoblatta.flow import Flow
from parcoblatta.flow.nodes import (
    BatchNode,
    GroupByNode,
    JsonNode,
    LimitNode,
    LinesNode,
    Node,
    WindowNode,
)

# transforms whose fields hypothesis can fill in (no files, regexes, code, ...)
NODES = st.one_of(
    # hypothesis can't infer a constrained `int | None`
    st.builds(BatchNode, size=st.none() | st.integers(min_value=1)),
    *map(st.from_type, (GroupByNode, JsonNode, LimitNode, LinesNode, WindowNode)),
)


def parse(transform) -> list[Node]:
    flow = Flow.model_validate({"source": {"text": "a"}, "transform": transform, "sink": {"stdout": None}})
    return flow.transform


def payload(node: Node) -> dict:
    return node.model_dump(exclude={"type"})


class TestFlowParse:
    @given(nodes=st.lists(NODES))
    def test_list_with_type(self, nodes: list[Node]):
        assert parse([n.model_dump() for n in nodes]) == nodes

    @given(nodes=st.lists(NODES))
    def test_list_without_type(self, nodes: list[Node]):
        assert parse([{n.type: payload(n)} for n in nodes]) == nodes

    # dict keys are unique, so each type can only appear once
    @given(nodes=st.lists(NODES, unique_by=lambda n: n.type))
    def test_shorthand_dict(self, nodes: list[Node]):
        assert parse({n.type: payload(n) for n in nodes}) == nodes

    def test_multi_key_dict_in_list_is_rejected(self):
        with pytest.raises(ValidationError, match="expected exactly 1 key, got 2"):
            parse([{"batch": None, "lines": None}])
