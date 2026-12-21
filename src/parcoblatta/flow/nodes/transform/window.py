from collections import deque
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class WindowTransform(ScalarModel, Transform):
    """ `[a, b, c, d, e]` with size 3, step 1 -> `[a, b, c], [b, c, d], [c, d, e]`

    Only full windows are emitted; a stream shorter than `size` emits nothing.
    """
    size: int = Field(gt=0)
    step: int = Field(default=1, gt=0)

    def stream(self, items):
        window = deque(maxlen=self.size)
        for i, item in enumerate(items, 1):
            window.append(item)
            if i >= self.size and (i - self.size) % self.step == 0:
                yield list(window)  # copy: the deque keeps changing
