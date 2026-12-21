from dataclasses import replace
from functools import cached_property
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, Template, TemplateError
from pydantic import Field, model_validator

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.nodes.source.file import expand
from parcoblatta.flow.validators.list import AutoList
from .base import Transform


class RenderTransform(ScalarModel, Transform):
    """ render jinja templates per record; each template's output becomes a record (fan-out)

    `text` is inline templates; `file` is template files (file, dir, or glob), rendered after
    `text`; `{% include %}` in a file resolves relative to its directory.
    Templates see `content` and `meta`:
        `{{ meta.file }}:{{ content.line }} {{ content.captures.name }}`
    Undefined variables raise instead of rendering as empty.
    """
    text: AutoList[str] = Field(default_factory=list)
    file: AutoList[Path] = Field(default_factory=list)

    @model_validator(mode="after")
    def _compiles(self):
        if not (self.text or self.file):
            raise ValueError("set at least one of: text, file")
        try:
            self._templates
        except (OSError, TemplateError) as e:
            raise ValueError(f"bad template: {e}") from e
        return self

    @cached_property
    def _templates(self) -> list[Template]:
        inline = Environment(undefined=StrictUndefined)
        templates = [inline.from_string(text) for text in self.text]
        for path in expand(self.file):
            env = Environment(loader=FileSystemLoader(path.parent), undefined=StrictUndefined)
            templates.append(env.get_template(path.name))
        return templates

    def stream(self, records):
        for record in records:
            for template in self._templates:
                yield replace(record, content=template.render(content=record.content, meta=record.meta))
