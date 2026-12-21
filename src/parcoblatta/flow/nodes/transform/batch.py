from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class BatchTransform(ScalarModel, Transform):
    """ `[a, b, c, d, e]` with size 2 -> `[a, b], [c, d], [e]` """
    size: int = Field(gt=0)

    def stream(self, items):
        for chunk in batched(items, self.size):
            yield list(chunk)
