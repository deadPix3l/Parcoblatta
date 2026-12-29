from typing import Annotated, TypeVar

from pydantic import BeforeValidator, Field

from parcoblatta.flow.nodes import Node

from .dict import add_type_to_dict, explode_to_single_key_dicts

_N = TypeVar("_N")
TypedNode = Annotated[
    _N,
    Field(discriminator="type"),
    BeforeValidator(add_type_to_dict)
]

def flow_section(s: str):
    return Annotated[
        list[TypedNode[Node.node_union(s)]],
        BeforeValidator(explode_to_single_key_dicts),
    ]
