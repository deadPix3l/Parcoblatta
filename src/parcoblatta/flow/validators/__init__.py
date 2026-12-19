from .list import ensure_list
from operator import attrgetter
from itertools import chain
from typing import Annotated, ClassVar, Literal, Union
from pydantic import BaseModel, BeforeValidator, Field, model_validator


def _type_from_name(name, bases):
    for b in chain.from_iterable(map(attrgetter("__mro__"), bases)):
        if name.endswith(b.__name__):
            return b.__name__.lower()


class FlowMeta(type(BaseModel)):
    _registry: dict = {}

    def __new__(mcs, name, bases, namespace, **kwargs):
        if "type" not in namespace.get("__annotations__", {}):
            if suffix := _type_from_name(name, bases):
                type_name = name.lower().removesuffix(suffix)
                namespace.setdefault("__annotations__", {})["type"] = Literal[type_name]
                namespace["type"] = type_name
        cls = super().__new__(mcs, name, bases, namespace, **kwargs)
        mro = cls.__mro__
        if BaseModel in mro:
            root = mro[mro.index(BaseModel) - 1]
            if root is not cls:
                mcs._registry.setdefault(root, []).append(cls)
        return cls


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
    members = FlowMeta._registry.get(root, [])
    normalize = make_union_normalizer(*members)
    return Annotated[Union[tuple(members)], BeforeValidator(normalize), Field(discriminator="type")]


class ScalarCoercible(BaseModel, metaclass=FlowMeta):  # noqa: F811
    _scalar_field: ClassVar[str]
    _scalar_types: ClassVar[tuple] = (str,)

    @model_validator(mode="before")
    @classmethod
    def coerce_scalar(cls, v):
        field = getattr(cls, "_scalar_field", None) or next(
            (f for f in cls.model_fields if f != "type"), None
        )
        if field and isinstance(v, cls._scalar_types):
            return {field: v}
        return v
