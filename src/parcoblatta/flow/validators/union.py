from typing import Annotated, Union
from pydantic import Field

from parcoblatta.flow.base_models.registry import Registry


def build_union(root: type[Registry]):
    """ discriminated union of every registered subclass of `root` """
    return Annotated[Union[tuple(root.members())], Field(discriminator="type")]
