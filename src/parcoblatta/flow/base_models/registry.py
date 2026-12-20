from typing import ClassVar, Self
from pydantic import BaseModel


class Registry(BaseModel):
    """ Track every subclass of a root

    A direct subclass of Registry is a root (e.g. Source); its descendants
    register themselves under it at class creation.

        Source.members()  ->  [FileSource, StdinSource, ...]
    """
    _members: ClassVar[list[type]]

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if Registry in cls.__bases__:
            cls._members = []
        else:
            cls._members.append(cls)

    @classmethod
    def members(cls) -> list[type[Self]]:
        return list(cls._members)
