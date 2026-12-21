from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from .base import Transform

class BatchTransform(ScalarModel, Transform):
    """ `[a, b, c, d, e]` with size 2 -> `[a, b], [c, d], [e]`

    Each batch is `Record([contents...], {"items": [metas...]})`.
    """
    size: int = Field(gt=0)

    def stream(self, records):
        for chunk in batched(records, self.size):
            yield Record([r.content for r in chunk], {"items": [r.meta for r in chunk]})
