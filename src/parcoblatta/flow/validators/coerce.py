
from .list import ensure_list
from .infer import InferDescriminatorMeta
from operator import attrgetter
from itertools import chain
from typing import Annotated, ClassVar, Literal, Union
from pydantic import BaseModel, BeforeValidator, Field, model_validator

class ScalarCoercible(BaseModel):  
    """ Allows certain types to set a default field if provided a single value

    Example:
        Instead of `{file: {path: str}}` you can do `{file: str}` and path is implied
    
    Select Which Value is implied:
        explicit (supercedes):
            _scalar_field = "path"

        implicit:
            first value defined in body (other than 'type' descriminator)
            # relies on python 3.7+ guaranteed dict key ordering

    Limitations:
        If you need to set more than one value, you must provide a dict

    """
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
