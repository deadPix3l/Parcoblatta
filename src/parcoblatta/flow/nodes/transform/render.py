from dataclasses import replace
from functools import cached_property
from pathlib import Path

from jinja2 import (
    Environment,
    FileSystemLoader,
    Undefined,
    StrictUndefined,
    Template,
    TemplateError,
)
from pydantic import Field, model_validator

from parcoblatta.flow.base_models import ScalarModel, TextFileScalarModel
from parcoblatta.flow.base_models.textfile import expand_paths
from parcoblatta.flow.validators.list import AutoList
from .base import Transform



class RenderTransform(TextFileScalarModel, Transform):
    """ render jinja templates per record; each template's output becomes a record (fan-out)

    `text` is inline templates; `file` is template files (file, dir, or glob), rendered after
    `text`; `{% include %}` in a file resolves relative to its directory.
    Templates see `content` and `meta`:
        `{{ meta.file }}:{{ content.line }} {{ content.captures.name }}`
    Undefined variables raise instead of rendering as empty.
    """
    _scalar_field = "text"

    strict: bool = True

    @model_validator(mode="after")
    def _compiles(self):
        try:
            self._templates
        except (OSError, TemplateError) as e:
            raise ValueError(f"bad template: {e}") from e
        return self

    @cached_property
    def _templates(self) -> list[Template]:
        inline = Environment(undefined=StrictUndefined if self.strict else Undefined)
        templates = [inline.from_string(text) for text in self.text]
        for path in expand_paths(self.file):
            env = Environment(
                loader=FileSystemLoader(path.parent),
                undefined=StrictUndefined if self.strict else Undefined
            )
            templates.append(env.get_template(path.name))
        return templates

    def transform_record(self, record):
        for template in self._templates:
            yield replace(
                    record,
                    content=template.render(
                            content=record.content,
                            meta=record.meta
                    )
            )
