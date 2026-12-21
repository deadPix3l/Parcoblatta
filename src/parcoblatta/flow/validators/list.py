from collections.abc import Iterable, Mapping
from typing import (
    overload,
    Any,
    Annotated,
    TypeVar,
)
from pydantic import BeforeValidator, Field

@overload
def ensure_list(value: None) -> list: ...

@overload
def ensure_list(value: str | bytes) -> list[str | bytes]: ...

@overload
def ensure_list[T](value: T | Iterable[T]) -> list[T]: ...

def ensure_list(value: Any) -> list:
    """wrap or convert value to a list."""
    if value is None:
        return []

    if isinstance(value, (str, bytes, Mapping)):
        return [value]

    if isinstance(value, Iterable):
        return list(value)

    return [value]

_L = TypeVar("_L")
AutoList = Annotated[list[_L], BeforeValidator(ensure_list)]
EmptyAutoList = Annotated[AutoList, Field(default_factory=list)]
