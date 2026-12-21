import re
from functools import cache

from pydantic import Field, model_validator

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


@cache
def _regex(pattern: str, flags: str) -> re.Pattern:
    try:
        return re.compile(f"(?{flags}){pattern}" if flags else pattern)
    except re.error as e:
        raise ValueError(f"bad regex {pattern!r}: {e}") from e


class GrepTransform(ScalarModel, Transform):
    """ keep records whose content matches `pattern` (`re.search`); drop the rest

    `flags` are inline regex flags: `"i"` -> `(?i)`, `"ms"` -> `(?ms)`.
    Put `lines` first to grep line by line. Content that isn't `str` never matches.
    """
    pattern: str
    flags: str = Field(default="", pattern="^[aimsux]*$")

    @model_validator(mode="after")
    def _compiles(self):
        _regex(self.pattern, self.flags)
        return self

    def __call__(self, content):
        if isinstance(content, str) and _regex(self.pattern, self.flags).search(content):
            yield content
