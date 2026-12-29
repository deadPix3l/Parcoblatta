from hypothesis import given
from hypothesis import strategies as st

from parcoblatta.flow.nodes import LimitNode


@given(c=st.integers(min_value=0, max_value=20), lst=st.lists(st.integers()))
def test_limit_is_enforced(c: int, lst: list[int]):
    limit = LimitNode(count=c)
    returned_len = len(list(limit.stream(lst)))

    assert returned_len <= len(lst)
    assert returned_len <= c
