from collections.abc import Mapping
from typing import Annotated, Union

from pydantic import BeforeValidator, Field

from parcoblatta.flow.base_models.registry import Registry
from parcoblatta.flow.base_models.scalar import ScalarModel
from .list import ensure_list


def make_normalizer(members: list[type]):
    """ `{key: inner}` -> `{"type": key, ...}` so the discriminator can pick a member """
    scalar_fields = {
        m.model_fields["type"].default: m.scalar_field()
        for m in members
        if issubclass(m, ScalarModel)
    }

    def normalize(v):
        if isinstance(v, Mapping) and "type" not in v and len(v) == 1:
            key, inner = next(iter(v.items()))
            if isinstance(inner, Mapping):
                return {"type": key, **inner}
            if inner is not None and (field := scalar_fields.get(key)):
                return {"type": key, field: inner}
            return {"type": key}
        return v
    return normalize


def expand(v):
    """ `{a: .., b: ..}` -> `[{a: ..}, {b: ..}]`, anything else -> ensure_list """
    if isinstance(v, Mapping) and "type" not in v:
        return [{k: inner} for k, inner in v.items()]
    return ensure_list(v)


def build_union(root: type[Registry]):
    """ discriminated union (on `type`) of every registered subclass of `root`

    Members register at import time, so call this after they are all imported.
    """
    members = root.members()
    if not members:
        raise TypeError(f"no subclasses registered for {root.__name__}")
    normalize = BeforeValidator(make_normalizer(members))
    if len(members) == 1:
        return Annotated[members[0], normalize]
    return Annotated[Union[tuple(members)], Field(discriminator="type"), normalize]


def build_union_list(root: type[Registry]):
    """ list of `build_union(root)`; also accepts a single item or a multi-key mapping """
    return Annotated[list[build_union(root)], BeforeValidator(expand)]
