from collections.abc import Mapping
from typing import ClassVar

from pydantic import BaseModel, model_validator


class ScalarModel(BaseModel):
    """ Allows certain types to set a default field if provided a single value

    Example:
        Instead of `{file: {path: str}}` you can do `{file: str}` and path is implied

    Select Which Value is implied:
        explicit (supercedes):
            _scalar_field = "path"

        implicit:
            first field defined in this class's own body (other than 'type' descriminator);
            inherited fields (e.g. `Node.meta`) are never implied
            # relies on python 3.7+ guaranteed dict key ordering

    Limitations:
        If you need to set more than one value, you must provide a dict

    """
    _scalar_field: ClassVar[str]

    @classmethod
    def scalar_field(cls) -> str | None:
        own = cls.__dict__.get("__annotations__", {})
        return getattr(cls, "_scalar_field", None) or next(
            (f for f in own if f in cls.model_fields and f != "type"), None
        )

    @model_validator(mode="before")
    @classmethod
    def coerce_scalar(cls, v):
        # unwrap `{<type>: value}` shorthand first (InferType), whatever the base order
        v = getattr(cls, "unwrap", lambda v: v)(v)
        if isinstance(v, (Mapping, BaseModel)):
            return v
        field = cls.scalar_field()
        return {field: v} if field else v

