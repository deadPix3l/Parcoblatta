import json
from functools import cached_property
from typing import Literal

from pydantic import Field, FilePath, model_validator

from ..base import Node


class WasmNode(Node):
    """ call `function` in a sandboxed WASM plugin (https://extism.org) with each record's content

    Needs the `wasm` extra: `pip install parcoblatta[wasm]`.

    Content that isn't `str` or `bytes` is sent as JSON. The output becomes the content, as text
    or parsed with `output: json`. A plugin error, or running past `timeout_ms`, raises.

    Plugins get no filesystem access, and network access only to `allowed_hosts`. `config` is
    readable by the plugin. `max_pages` caps its memory, in 64 KiB pages.
    One plugin instance serves every record, so a plugin can keep state between them.
    """
    path: FilePath
    function: str
    config: dict[str, str] = Field(default_factory=dict)
    allowed_hosts: list[str] = Field(default_factory=list)
    timeout_ms: int = Field(default=30_000, gt=0)
    max_pages: int | None = Field(default=None, gt=0)
    output: Literal["text", "json"] = "text"

    @model_validator(mode="after")
    def _loads(self):
        if not self._plugin.function_exists(self.function):
            raise ValueError(f"{self.path} has no function {self.function!r}")
        return self

    @cached_property
    def _plugin(self):
        try:
            import extism
        except ImportError as e:
            raise ValueError("extism is not installed: install `parcoblatta[wasm]`") from e
        manifest = {
            "wasm": [{"data": self.path.read_bytes()}],
            "config": self.config,
            "allowed_hosts": self.allowed_hosts,
            "timeout_ms": self.timeout_ms,
        }
        if self.max_pages:
            manifest["memory"] = {"max_pages": self.max_pages}
        try:
            # functions=[]: don't expose host functions registered elsewhere in the process
            return extism.Plugin(manifest, wasi=True, functions=[])
        except extism.Error as e:
            raise ValueError(f"could not load {self.path}: {e}") from e

    def __call__(self, content):
        if not isinstance(content, (str, bytes)):
            content = json.dumps(content, default=str)
        result = self._plugin.call(self.function, content)
        yield json.loads(result) if self.output == "json" else result.decode("utf-8", errors="replace")

    def write(self, record):
        for _ in self(record):
            pass
