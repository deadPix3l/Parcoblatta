from itertools import batched
from pydantic import Field

from .base import Transform

class LinesTransform(Transform):
    """ `"a\\nb\\nc"` with n=2 -> `"a\\nb"`, `"c"` """
    n: int = Field(default=1, gt=0)

    def __call__(self, text: str):
        for chunk in batched(text.splitlines(), self.n):
            yield "\n".join(chunk)
