import os
import re
from typing import Self
import yaml
from pydantic import BaseModel
from pathlib import Path

class EnvLoader(yaml.SafeLoader):
    """ SafeLoader plus `!env`, which reads environment variables as strings

        !env API_KEY                   ->  the value of API_KEY
        !env "Bearer {env: API_KEY}"   ->  the text, with each `{env: NAME}` replaced
    """

def _env(loader: EnvLoader, node: yaml.Node) -> str:
    def lookup(name: str) -> str:
        if name not in os.environ:
            raise yaml.constructor.ConstructorError(
                None, None, f"environment variable {name!r} is not set", node.start_mark
            )
        return os.environ[name]

    value = loader.construct_scalar(node)
    if "{env:" not in value:
        return lookup(value)
    return re.sub(r"\{env:([^{}]*)\}", lambda m: lookup(m[1].strip()), value)

EnvLoader.add_constructor("!env", _env)

# a BaseModel that can be parsed from yaml
class YamlModel(BaseModel):
    @classmethod
    def from_yaml(
        cls,
        content: Path | str,
        *,
        as_string: bool = False,
        encoding: str = "utf-8",
        **kwargs,
    ) -> Self:
        content = str(content) if as_string else Path(content).read_text(encoding=encoding)
        return cls.model_validate_yaml(content, **kwargs)

    @classmethod
    def model_validate_yaml(
        cls,
        yaml_data: str | bytes,
        **kwargs
    ) -> Self:
        return cls.model_validate(yaml.load(yaml_data, Loader=EnvLoader), **kwargs)

