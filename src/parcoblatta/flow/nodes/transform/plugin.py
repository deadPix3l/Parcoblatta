from collections.abc import Callable, Iterator
from functools import cached_property
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ImportString

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


class SignatureArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    args: list[Any] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)


class ImportlibTransform(ScalarModel, Transform):
    """ import `func` (`package.module:name`) and call it with each record's content

    WARNING:
        running untrusted third-party code is DANGEROUS!
        KNOW THE RISKS, YOUVE BEEN WARNED!

    `unpack` sets how content is passed:
        unset:  `func(content)`
        args:   `func(*content)`
        kwargs: `func(**content)`
        both:   content is `{args: [...], kwargs: {...}}`
    `kwargs` are defaults for every call; keywords from content override them.

    With `init` (`{}` for no arguments), `func` is called once with those arguments and the
    result is called for each record instead. `method` calls that method of the object.

    A returned iterator (e.g. a generator) gives one record per item; any other value,
    lists included, is one record.
    """
    func: ImportString[Callable[..., Any]]
    init: SignatureArgs | None = None
    method: str | None = None
    unpack: Literal["args", "kwargs", "both"] | None = None
    kwargs: dict[str, Any] = Field(default_factory=dict)

    @cached_property
    def _target(self) -> Callable[..., Any]:
        target = self.func
        if self.init is not None:
            target = target(*self.init.args, **self.init.kwargs)
        return getattr(target, self.method) if self.method else target

    def _signature(self, content) -> tuple[list, dict]:
        match self.unpack:
            case "args":
                return content, {}
            case "kwargs":
                return [], content
            case "both":
                call = SignatureArgs.model_validate(content)
                return call.args, call.kwargs
            case _:
                return [content], {}

    def __call__(self, content):
        args, kwargs = self._signature(content)
        result = self._target(*args, **(self.kwargs | kwargs))
        if isinstance(result, Iterator):
            yield from result
        else:
            yield result
