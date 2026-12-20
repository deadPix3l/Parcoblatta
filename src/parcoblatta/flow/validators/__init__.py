from .list import ensure_list, AutoList
from .infer import InferDescriminatorMeta
from parcoblatta.flow.base_models.scalar import ScalarModel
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



def build_union(root: type):
    members = InferDescriminatorMeta._registry.get(root, [])
    normalize = make_union_normalizer(*members)
    return Annotated[Union[tuple(members)], BeforeValidator(normalize), Field(discriminator="type")]


