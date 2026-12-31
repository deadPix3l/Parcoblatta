import logging
from dataclasses import replace
from functools import cached_property

from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    Template,
    TemplateError,
    Undefined,
)
from pydantic import model_validator
from pydantic_ai import Agent
from pydantic_ai.agent import AgentSpec

from parcoblatta.flow.base_models import ScalarModel, TextFileScalarModel
from parcoblatta.flow.base_models.textfile import expand_paths

from ..base import Node

logger = logging.getLogger(__name__)


class LlmNode(ScalarModel, Node):
    """ send each record to a model; the reply text becomes the content

    `prompt` is jinja templates that see `content` and `meta`: inline text, or `{file: ...}`
    for template files (like `render`). Each template is a separate request and gives its own
    record. Without `prompt`, the content is sent as is (non-`str` content as its `str()`).
    `model` is a `provider:model` name, e.g. `anthropic:claude-opus-5-5`, `openai:gpt-4o`,
    `ollama:llama3`; the provider's API key comes from its usual environment variable
    (`ANTHROPIC_API_KEY`, ...). `spec` is a pydantic-ai agent spec for anything else, e.g.
    `{instructions: ...}`; it can also hold the `model`.
    """
    prompt: TextFileScalarModel | None = None
    model: str | None = None
    spec: AgentSpec = AgentSpec()
    keep_prompts: bool = False
    strict: bool = True

    @model_validator(mode="after")
    def _compiles(self):
        try:
            _ = self._templates
        except (OSError, TemplateError) as e:
            raise ValueError(f"bad prompt template: {e}") from e
        return self

    @model_validator(mode="after")
    def _model_goes_in_spec(self):
        if self.model is not None:
            if self.spec.model not in (None, self.model):
                raise ValueError("set the model once: in `model` or in `spec`")
            self.spec = self.spec.model_copy(update={"model": self.model})
        return self

    @cached_property
    def _templates(self) -> list[Template]:
        if self.prompt is None:
            return []
        inline = Environment(undefined=StrictUndefined if self.strict else Undefined)
        templates = [inline.from_string(text) for text in self.prompt.text]
        for path in expand_paths(self.prompt.file):
            env = Environment(
                loader=FileSystemLoader(path.parent),
                undefined=StrictUndefined if self.strict else Undefined,
            )
            templates.append(env.get_template(path.name))
        return templates

    @cached_property
    def _agent(self) -> Agent:
        # provider/API key are checked on the first request, so a flow loads (e.g. --dry-run) without one
        return Agent.from_spec(self.spec)

    def transform_record(self, record):
        prompts = [
            template.render(content=record.content, meta=record.meta)
            for template in self._templates
        ] or [str(record.content)]
        for prompt in prompts:
            logger.debug("sending %d chars to %s", len(prompt), self.spec.model)
            output = self._agent.run_sync(prompt).output
            logger.debug("%s replied with %d chars", self.spec.model, len(output))
            yield replace(record, content=output)
