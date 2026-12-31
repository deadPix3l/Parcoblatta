import json
import logging
import os
import re
import time
from dataclasses import replace
from datetime import timedelta
from functools import cached_property
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    Template,
    TemplateError,
    Undefined,
)
from pydantic import ConfigDict, Field, model_validator
from pydantic_ai import Agent
from pydantic_ai.agent import AgentSpec

from parcoblatta.flow.base_models import ScalarModel, TextFileScalarModel
from parcoblatta.flow.base_models.textfile import expand_paths

from ..base import Node

logger = logging.getLogger(__name__)


class LlmCache(ScalarModel):
    """ `true`/`false`, or `{expiry: 7d}` to turn it on with another expiry """
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    expiry: timedelta = Field(default=timedelta(days=30), gt=timedelta(0))


class LlmNode(ScalarModel, Node):
    """ send each record to a model; the reply text becomes the content

    `prompt` is jinja templates that see `content` and `meta`: inline text, or `{file: ...}`
    for template files (like `render`). Each template is a separate request and gives its own
    record. Without `prompt`, the content is sent as is (non-`str` content as its `str()`).
    `model` is a `provider:model` name, e.g. `anthropic:claude-opus-5-5`, `openai:gpt-4o`,
    `ollama:llama3`; the provider's API key comes from its usual environment variable
    (`ANTHROPIC_API_KEY`, ...). `spec` is a pydantic-ai agent spec for anything else, e.g.
    `{instructions: ...}`; it can also hold the `model`. One of the two must set it.
    `llm: provider:model` is short for `llm: {model: provider:model}`.

    `cache: true` saves replies in `~/.cache/parcoblatta/llm` (or under `$XDG_CACHE_HOME`) and
    reuses them for the same prompt and spec. A reply expires 30 days after it was saved, however
    often it is used; `cache: {expiry: 7d}` changes that.
    """
    _scalar_field = "model"

    prompt: TextFileScalarModel | None = None
    model: str | None = None
    spec: AgentSpec = AgentSpec()
    keep_prompts: bool = False
    strict: bool = True
    cache: LlmCache = LlmCache(enabled=False)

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
            if re.search(r"\s|{{", self.model):
                raise ValueError(f"{self.model!r} looks like a prompt, not a model; use `prompt:`")
            if self.spec.model not in (None, self.model):
                raise ValueError("set the model once: in `model` or in `spec`")
            self.spec = self.spec.model_copy(update={"model": self.model})
        if self.spec.model is None:
            raise ValueError("set a model, e.g. `model: anthropic:claude-opus-5-5`")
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

    @cached_property
    def _cache_dir(self) -> Path:
        """ created, and cleared of expired replies, on first use """
        path = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "parcoblatta" / "llm"
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        # mtime is when the reply expires (see `_reply`): other nodes' expiry may differ from ours
        # a minute's grace, so as not to delete a file that another run is still writing
        cutoff = time.time() - 60
        expired = [f for f in path.iterdir() if f.stat().st_mtime < cutoff]
        for f in expired:
            f.unlink(missing_ok=True)
        logger.info("llm cache: %s (removed %d expired)", path, len(expired))
        return path

    def _reply(self, prompt: str):
        """ the model's output for `prompt`, from the cache if it's on """
        if not self.cache.enabled:
            return self._agent.run_sync(prompt).output
        key = json.dumps([self.spec.model_dump(mode="json"), prompt], sort_keys=True)
        file = self._cache_dir / sha256(key.encode()).hexdigest()
        expiry = self.cache.expiry.total_seconds()
        if file.exists():
            cached = json.loads(file.read_text(encoding="utf-8"))
            if time.time() < cached["saved"] + expiry:
                logger.debug("using cached reply %s", file)
                return cached["output"]
        output = self._agent.run_sync(prompt).output
        saved = time.time()
        # rename into place, so an interrupted run can't leave half a reply
        with NamedTemporaryFile("w", dir=self._cache_dir, encoding="utf-8", delete=False) as tmp:
            json.dump({"saved": saved, "output": output}, tmp)
        os.utime(tmp.name, (saved, saved + expiry))
        os.replace(tmp.name, file)
        return output

    def transform_record(self, record):
        prompts = [
            template.render(content=record.content, meta=record.meta)
            for template in self._templates
        ] or [str(record.content)]
        for prompt in prompts:
            logger.debug("sending %d chars to %s", len(prompt), self.spec.model)
            output = self._reply(prompt)
            logger.debug("%s replied with %d chars", self.spec.model, len(output))
            yield replace(record, content=output)
