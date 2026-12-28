from typing import ClassVar
from pydantic import BaseModel

from typing import Literal
from collections.abc import Iterable, Iterator, Mapping


class Registry(BaseModel):
    """ Track every subclass of a root, keyed by its `type`

    A direct subclass of Registry is a root (e.g. Node); its descendants
    register themselves under it once pydantic has built them.

        Node.members  ->  {"file": FileNode, "stdin": StdinNode, ...}
    """
    members: ClassVar[dict[str, type]]


    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs):
        super().__pydantic_init_subclass__(**kwargs)
        if Registry in cls.__bases__:
            cls.members = {}
        else:
            cls.members[cls.model_fields["type"].default] = cls
