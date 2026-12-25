

from pydantic import BaseModel, Field
from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

from typing import Any
from functools import cached_property
from importlib import import_module

ContentKeyStr = Annotated[str, Field(min_length=1)]
ContentKeyInt = Annotated[int, Field(ge=0)]

class SignatureArgs(BaseModel):
    args: list[Any] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)

class ImportlibTransform(ScalarModel, Transform):
    """ import external code dynamically

    WARNING:
        running untrusted third-party code is DANGEROUS!
        KNOW THE RISKS, YOUVE BEEN WARNED!

    The idea is sound, but i absolutely hate the calling conventions.
    figure this out better
    """
    name: str
    init: SignatureArgs = SignatureArgs()
    coerce: bool = True

    @cached_property
    def _imported_func(self):
        imported = import_module(self.name)
        if isinstance(imported, type):
            imported = imported(*self.init.args, **self.init.kwargs)

        return imported

    @staticmethod
    def _coerce_value(content):
        if not self.coerce:
            return content

        signature = tuple(list(), dict())
        if isinstance(content, Mapping):
            return ([], content)
        elif isinstance(content, (str, bytes)):
            return ([content], dict())
        elif isinstance(content, Sequence):
            if len(content) == 2 and isinstance(content[1], dict):
                *a, b = content
                return (a, b)
        raise ValueError("uncoercable value: `{content!s}`".format(content=content))


    def __call__(self, content):
        content = self._coerce_value(content)
        yield self._imported_func(*content[0], **content[1])

