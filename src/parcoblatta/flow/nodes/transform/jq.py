from typing import Annotated

import jq
from pydantic import PlainSerializer, PlainValidator, WithJsonSchema

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


JqProgram = Annotated[
    jq._Program,
    PlainValidator(lambda v: v if isinstance(v, jq._Program) else jq.compile(v)),  # ValueError on a bad filter
    PlainSerializer(lambda p: p.program_string, return_type=str),
    WithJsonSchema({"type": "string"}),
]


class JqTransform(ScalarModel, Transform):
    """ run `filter` on each record's content; every value it outputs becomes a record

    `str` content is parsed as JSON text: several values in one string (e.g. JSON Lines)
    are each run through the filter. Other content (`dict`, `list`, ...) is passed as is.
    Invalid JSON or a jq runtime error raises `ValueError`.
    """
    filter: JqProgram

    def __call__(self, content):
        yield from (
            self.filter.input_text(content)
            if isinstance(content, str)
            else self.filter.input_value(content)
        )
