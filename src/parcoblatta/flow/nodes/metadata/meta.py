from dataclasses import replace

from pydantic import field_validator

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node


class KeepNode(ScalarModel, Node):
    """ save each record's content in its meta as `name`; the content itself is unchanged

    Later `render` and `llm` templates see it as `meta.<name>`. An existing `name` is overwritten;
    `content` is rejected because sinks with `meta: true` use that key.
    """
    # explicit, so `drop` and `restore` inherit the shorthand too
    _scalar_field = "name"

    name: str

    @field_validator("name")
    @classmethod
    def _not_content(cls, v):
        if v == "content":
            raise ValueError("'content' is reserved, pick another name")
        return v

    def transform_record(self, record):
        yield replace(record, meta={**record.meta, self.name: record.content})


class DropNode(KeepNode):
    """ delete `name` from record.meta; the content itself is unchanged """

    def transform_record(self, record):
        yield replace(record, meta={k:v for k,v in record.meta.items() if k != self.name})


class RestoreNode(KeepNode):
    """ restore `record.content` from `record.meta.name`; previous content is lost """

    def transform_record(self, record):
        yield replace(record, content=record.meta[self.name])
