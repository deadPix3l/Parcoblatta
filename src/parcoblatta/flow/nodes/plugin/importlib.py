from collections.abc import Callable, Iterator
from functools import cached_property
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ImportString

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record

from ..base import Node


class SignatureArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    args: list[Any] = Field(default_factory=list)
    kwargs: dict[str, Any] = Field(default_factory=dict)


class ImportlibNode(ScalarModel, Node):
    """ import `func` (`package.module:name`) and call it with each record's content

    WARNING:
        running untrusted third-party code is DANGEROUS!
        KNOW THE RISKS, YOUVE BEEN WARNED!

    `unpack` sets how content is passed:
        unset:  `func(content)`
        args:   `func(*content)`
        kwargs: `func(**content)`
        both:   content is `{args: [...], kwargs: {...}}`
    `args` are added to every call, after those from content, or before them with `args_before`.
    `kwargs` are defaults for every call; keywords from content override them.

    As a source, `func` is called once with only `args` and `kwargs`. As a sink, its result is
    discarded.

    With `init` (`{}` for no arguments), `func` is called once with those arguments and the
    result is called for each record instead. `method` calls that method of the object.

    A returned iterator (e.g. a generator) gives one record per item; any other value,
    lists included, is one record.
    """
    func: ImportString[Callable[..., Any]]
    init: SignatureArgs | None = None
    method: str | None = None
    unpack: Literal["args", "kwargs", "both"] | None = None
    args: list[Any] = Field(default_factory=list)
    args_before: bool = False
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

    def _call_function(self, *args, **kwargs):
        args = [*self.args, *args] if self.args_before else [*args, *self.args]
        result = self._target(*args, **(self.kwargs | kwargs))
        if isinstance(result, Iterator):
            yield from result
        else:
            yield result

    def __call__(self, content):
        args, kwargs = self._signature(content)
        yield from self._call_function(*args, **kwargs)

    def read(self):
        for content in self._call_function():
            yield Record(content)

    def write(self, record):
        for _ in self(record):
            pass
