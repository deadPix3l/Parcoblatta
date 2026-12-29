from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, model_validator


class InferType(BaseModel):
    """ Infer the `type` discriminator from the class name

    Example:
        class SomethingNode(Node):
            type: Literal["something"] = "something" # this is very redundant

        is inferred as:
            type = 'SomethingNode'.removesuffix('Node').lower()

    The suffix is the name of the nearest ancestor (below InferType) that ends the class name.
    Declaring `type` explicitly skips inference.

    Shorthand:
        `{<type>: payload}`, with or without `type`, is unwrapped to `payload` (`None` -> `{}`)
            {"file": "a.py"}  ->  "a.py"
            {"stdin": None}   ->  {}
    """

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, v):
        field = cls.model_fields.get("type")
        if field and isinstance(v, Mapping) and v.keys() - {"type"} == {field.default}:
            return {} if v[field.default] is None else v[field.default]
        return v

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "type" in cls.__dict__.get("__annotations__", {}):
            return
        suffix = next((
            b.__name__ for b in cls.__mro__[1:]
            if issubclass(b, InferType) and b is not InferType and cls.__name__.endswith(b.__name__)
        ), None)
        if suffix:
            name = cls.__name__.removesuffix(suffix).lower()
            cls.__annotations__["type"] = Literal[name]
            cls.type = name
