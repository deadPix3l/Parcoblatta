from .list import ensure_list
from .infer import InferDescriminatorMeta
from .coerce import ScalarCoercible
from operator import attrgetter
from itertools import chain
from typing import Annotated, ClassVar, Literal, Union
from pydantic import BaseModel, BeforeValidator, Field, model_validator


def make_normalizer(scalar_fields: dict[str, str]):
    def normalize(v):
        if isinstance(v, dict) and "type" not in v:
            key, inner = next(iter(v.items()))
            if isinstance(inner, dict):
                return {"type": key, **inner}
            elif inner is None:
                return {"type": key}
            elif field := scalar_fields.get(key):
                return {"type": key, field: inner}
            else:
                return {"type": key}
        return v
    return normalize


def make_union_normalizer(*types: type):
    scalar_fields = {}
    for t in types:
        if issubclass(t, ScalarCoercible):
            type_val = t.model_fields["type"].default
            field = getattr(t, "_scalar_field", None) or next(
                (f for f in t.model_fields if f != "type"), None
            )
            if field:
                scalar_fields[type_val] = field
    return make_normalizer(scalar_fields)


def build_union(root: type):
    members = InferDescriminatorMeta._registry.get(root, [])
    normalize = make_union_normalizer(*members)
    return Annotated[Union[tuple(members)], BeforeValidator(normalize), Field(discriminator="type")]


