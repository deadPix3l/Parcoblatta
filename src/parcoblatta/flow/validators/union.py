from collections.abc import Mapping
from typing import Annotated, Union

from pydantic import BeforeValidator, Discriminator, Tag

from parcoblatta.flow.base_models.registry import Registry
from .list import ensure_list


def tag_of(val):
    """ explicit `type`, or the shorthand key: `{file: ...}` -> "file" """
    if isinstance(val, Mapping):
        return val.get("type") or next(iter(val), None)
    return getattr(val, "type", None)


def expand(val):
    """ `{a: .., b: ..}` -> `[{a: ..}, {b: ..}]`, anything else -> ensure_list """
    if isinstance(val, Mapping) and "type" not in val:
        return [{k: inner} for k, inner in val.items()]
    return ensure_list(val)


def build_union(root: type[Registry]):
    """ discriminated union (on `type`) of every registered subclass of `root`

    Members register at import time, so call this after they are all imported.
    """
    members = [Annotated[m, Tag(t)] for t, m in root.members.items()]
    if not members:
        raise TypeError(f"no subclasses registered for {root.__name__}")
    if len(members) == 1:
        return members[0]
    return Annotated[Union[tuple(members)], Discriminator(tag_of)]


def build_union_list(root: type[Registry]):
    """ list of `build_union(root)`; also accepts a single item or a multi-key mapping """
    return Annotated[list[build_union(root)], BeforeValidator(expand)]
