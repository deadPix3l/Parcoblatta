from collections import deque
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from .base import Transform

class WindowTransform(ScalarModel, Transform):
    """ sliding windows of `size` records

    `[a, b, c, d, e]` with size 3, step 1 -> `[a, b, c], [b, c, d], [c, d, e]`

    Only full windows are emitted; a stream shorter than `size` emits nothing.
    Each window is `Record([contents...], {"items": [metas...]})`.
    """
    size: int = Field(gt=0)
    step: int = Field(default=1, gt=0)

    def stream(self, records):
        window = deque(maxlen=self.size)
        for i, record in enumerate(records, 1):
            window.append(record)
            if i >= self.size and (i - self.size) % self.step == 0:
                yield Record([r.content for r in window], {"items": [r.meta for r in window]})
