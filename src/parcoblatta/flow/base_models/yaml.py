import os
import re
from functools import partial
from itertools import chain
from pathlib import Path
from typing import IO, Self

import yaml
from pydantic import BaseModel


class FlowLoader(yaml.SafeLoader):
    """ SafeLoader plus `!env` (environment variables, as strings) and `!include` (other YAML files)

        !env API_KEY                   ->  the value of API_KEY
        !env "Bearer {env: API_KEY}"   ->  the text, with each `{env: NAME}` replaced
        !include steps.yml             ->  the contents of steps.yml, relative to the including file
        [a, !include list.yml]         ->  an included list is spliced into the list around it
    """
    def __init__(self, stream, parents: tuple[Path, ...] = ()):
        super().__init__(stream)
        self.parents = parents

    def construct_sequence(self, node, deep=False):
        items = super().construct_sequence(node, deep)
        return list(chain.from_iterable(
            v if n.tag == "!include" and isinstance(v, list) else [v]
            for n, v in zip(node.value, items)
        ))

def _env(loader: FlowLoader, node: yaml.Node) -> str:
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

def _include(loader: FlowLoader, node: yaml.Node):
    # `name` is the file's path; for a plain string it is "<unicode string>"
    # so paths are relative to the cwd
    parents = (*loader.parents, Path(loader.name).resolve())
    path = Path(loader.name).parent / loader.construct_scalar(node)
    if path.resolve() in parents:
        raise yaml.constructor.ConstructorError(
            None,
            None,
            f"{str(path)!r} includes itself",
            node.start_mark
        )
    try:
        with path.open("rb") as f:
            return yaml.load(f, Loader=partial(FlowLoader, parents=parents))
    except OSError as e:
        raise yaml.constructor.ConstructorError(
            None,
            None,
            f"cannot include {str(path)!r}: {e.strerror}",
            node.start_mark
        ) from e

FlowLoader.add_constructor("!env", _env)
FlowLoader.add_constructor("!include", _include)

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
        if as_string:
            return cls.model_validate_yaml(str(content), **kwargs)
        # pass the open file, not its text: the loader needs its path for `!include`
        with Path(content).open(encoding=encoding) as f:
            return cls.model_validate_yaml(f, **kwargs)

    @classmethod
    def model_validate_yaml(
        cls,
        yaml_data: str | bytes | IO,
        **kwargs
    ) -> Self:
        return cls.model_validate(yaml.load(yaml_data, Loader=FlowLoader), **kwargs)

