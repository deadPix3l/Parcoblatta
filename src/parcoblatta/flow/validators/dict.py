from collections.abc import Mapping
from typing import Any

from .list import ensure_list


def add_type_to_dict(d: Any) -> Any:
    """ `{a: ..}` -> `{type: a, a: ..}`; typed dicts and non-dicts pass through """
    if not isinstance(d, Mapping) or "type" in d:
        return d
    if len(d) == 1:
        k, v = next(iter(d.items()))
        return {"type": k, k: v}
    raise ValueError(f"expected exactly 1 key, got {len(d)}; cannot infer 'type'")

def explode_to_single_key_dicts(d: Any) -> list:
    """ `{a: .., b: ..}` -> `[{a: ..}, {b: ..}]`, anything else -> ensure_list """
    if isinstance(d, Mapping) and "type" not in d:
        return [{k: v} for k, v in d.items()]
    return ensure_list(d)
