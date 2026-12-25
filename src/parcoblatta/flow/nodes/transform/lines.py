from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class LinesTransform(ScalarModel, Transform):
    """ split text into lines, or chunks of `n` lines

    `"a\\nb\\nc"` with n=2 -> `"a\\nb"`, `"c"` """
    n: int = Field(default=1, gt=0)

    def __call__(self, text: str):
        for chunk in batched(text.splitlines(), self.n):
            yield "\n".join(chunk)
