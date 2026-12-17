from collections.abc import Iterable, Mapping
from typing import overload, Any

@overload
def ensure_list(value: None) -> list: ...

@overload
def ensure_list(value: str | bytes) -> list[str | bytes]: ...

@overload
def ensure_list[K, V](value: Mapping[K,V]) -> list[tuple[K,V]]: ...

@overload
def ensure_list[T](value: T | Iterable[T]) -> list[T]: ...

def ensure_list(value: Any) -> list:
    """wrap or convert value to a list."""
    if value is None:
        return []

    if isinstance(value, (str, bytes)):
        return [value]

    if isinstance(value, Mapping):
        return list(value.items())

    if isinstance(value, Iterable):
        return list(value)

    return [value]
