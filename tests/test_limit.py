from hypothesis import given, strategies as st

from parcoblatta.flow.nodes.transform import LimitTransform


@given(c=st.integers(min_value=0, max_value=20), lst=st.lists(st.integers()))
def test_limit_is_enforced(c: int, lst: list[int]):
    limit = LimitTransform(count=c)
    returned_len = len(list(limit.stream(lst)))

    assert returned_len <= len(lst)
    assert returned_len <= c
