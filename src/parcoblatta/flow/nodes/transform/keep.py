from dataclasses import replace

from pydantic import Field, field_validator

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


class KeepTransform(ScalarModel, Transform):
    """ save each record's content in its meta as `name`; the content itself is unchanged

    Later `render` and `llm` templates see it as `meta.<name>`. An existing `name` is overwritten;
    `content` is rejected because sinks with `meta: true` use that key.
    """
    name: str
    alias: str = Field(alias="as")

    @field_validator("name")
    @classmethod
    def _not_content(cls, v):
        if v == "content":
            raise ValueError("'content' is reserved, pick another name")
        return v

    def stream(self, records):
        for record in records:
            yield replace(record, meta={**record.meta, (self.alias or self.name): record.content})
