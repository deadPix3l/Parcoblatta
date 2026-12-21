from collections.abc import Iterable, Iterator
from itertools import chain

from pydantic import ConfigDict

from parcoblatta.flow.base_models import InferType, Registry

class Transform(InferType, Registry):
    model_config = ConfigDict(extra="forbid")

    def stream(self, items: Iterable) -> Iterator:
        """ default: `self(item)` for each item; override to keep state across items """
        return chain.from_iterable(map(self, items))
