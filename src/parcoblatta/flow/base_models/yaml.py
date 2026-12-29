import os
import re
from pathlib import Path
from typing import IO, Self

from ruamel.yaml import YAML
from ruamel.yaml.constructor import SafeConstructor, ConstructorError
from ruamel.yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from pydantic import BaseModel


class FlowConstructor(SafeConstructor):
    """ SafeConstructor plus `!env` (environment variables, as strings) and `!include` (other YAML files)

        !env API_KEY                   ->  the value of API_KEY
        !env "Bearer {env: API_KEY}"   ->  the text, with each `{env: NAME}` replaced
        !include steps.yml             ->  the contents of steps.yml, relative to the including file
        [a, !include list.yml]         ->  an included list is spliced into the list around it
        <<: !include base.yml          ->  an included mapping is merged into the mapping around it
    """
    def construct_document(self, node):
        return super().construct_document(
            _expand_includes(node, (Path(node.start_mark.name).resolve(),))
        )

def _env(loader, node) -> str:
    def lookup(name: str) -> str:
        if name not in os.environ:
            raise ConstructorError(
                None, None, f"environment variable {name!r} is not set", node.start_mark
            )
        return os.environ[name]

    value = loader.construct_scalar(node)
    if "{env:" not in value:
        return lookup(value)
    return re.sub(r"\{env:([^{}]*)\}", lambda m: lookup(m[1].strip()), value)

def _expand_includes(node: Node, parents: tuple[Path, ...]) -> Node:
    # includes are replaced before construction, so that `<<` sees the included mapping
    if node.tag == "!include":
        return _include(node, parents)
    if isinstance(node, MappingNode):
        node.value = [(k, _expand_includes(v, parents)) for k, v in node.value]
    elif isinstance(node, SequenceNode):
        items = []
        for child in node.value:
            expanded = _expand_includes(child, parents)
            if child.tag == "!include" and isinstance(expanded, SequenceNode):
                items.extend(expanded.value)
            else:
                items.append(expanded)
        node.value = items
    return node

def _include(node: Node, parents: tuple[Path, ...]) -> Node:
    if not isinstance(node, ScalarNode):
        raise ConstructorError(None, None, "!include expects a file path", node.start_mark)
    # `name` is the file's path; for a plain string it is "<unicode string>"
    # so paths are relative to the cwd
    path = Path(node.start_mark.name).parent / node.value
    if path.resolve() in parents:
        raise ConstructorError(None, None, f"{str(path)!r} includes itself", node.start_mark)
    try:
        included = YAML(typ="safe").compose(path)
    except OSError as e:
        raise ConstructorError(
            None, None, f"cannot include {str(path)!r}: {e.strerror}", node.start_mark
        ) from e
    if included is None:  # an empty file
        return ScalarNode("tag:yaml.org,2002:null", "", node.start_mark, node.end_mark)
    return _expand_includes(included, (*parents, path.resolve()))

FlowConstructor.add_constructor("!env", _env)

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
        yaml = YAML(typ="safe")
        yaml.Constructor = FlowConstructor
        return cls.model_validate(yaml.load(yaml_data), **kwargs)

