
from .list import ensure_list
from operator import attrgetter
from itertools import chain
from typing import Annotated, ClassVar, Literal, Union
from pydantic import BaseModel, BeforeValidator, Field, model_validator


def _type_from_name(name, bases):
    return next((
        name.removesuffix(b.__name__).lower()
        for b in chain.from_iterable(map(attrgetter("__mro__"), bases)) 
        if name.endswith(b.__name__)),
        None
    )

class InferDescriminatorMeta(type(BaseModel)):
    """ Infer descriminator from class name

    Example:
        Class SomethingSource(Source):
            type: Literal["something"] = "something" # this is very redundant
        
        Before the class if fully created, infer:
            type = 'SomethingSource'.removesuffix('Source').lower()

    """

    def __new__(mcs, name, bases, namespace, **kwargs):
        namespace.setdefault("__annotations__", {})
        if "type" not in namespace["__annotations__"]:
            if type_name := _type_from_name(name, bases):
                namespace["__annotations__"]["type"] = Literal[type_name]
                namespace["type"] = type_name
        return super().__new__(mcs, name, bases, namespace, **kwargs)

