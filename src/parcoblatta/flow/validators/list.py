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

def add_type_to_dict(d: Any) -> Any:
    """ `{a: ..}` -> `{type: a, a: ..}`; typed dicts and non-dicts pass through """
    if not isinstance(d, Mapping) or "type" in d:
        return d
    if len(d) == 1:
        k, v = next(iter(d.items()))
        return {"type": k, k: v}
    raise ValueError(f"expected exactly 1 key, got {len(d)}; cannot infer 'type'")

def explode_to_single_key_dicts(d: Any) -> list:
    """ `{a: .., b: ..}` -> `[{a: ..}, {b: ..}]`, anything else -> ensure_list """
    if isinstance(d, Mapping) and "type" not in d:
        return [{k: v} for k, v in d.items()]
    return ensure_list(d)

_N = TypeVar("_N")
TypedNode = Annotated[
    _N,
    Field(discriminator="type"),
    BeforeValidator(add_type_to_dict)
]

