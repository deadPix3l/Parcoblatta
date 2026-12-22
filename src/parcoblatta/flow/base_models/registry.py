from typing import ClassVar
from pydantic import BaseModel


class Registry(BaseModel):
    """ Track every subclass of a root, keyed by its `type`

    A direct subclass of Registry is a root (e.g. Source); its descendants
    register themselves under it once pydantic has built them.

        Source.members  ->  {"file": FileSource, "stdin": StdinSource, ...}
    """
    members: ClassVar[dict[str, type]]

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs):
        super().__pydantic_init_subclass__(**kwargs)
        if Registry in cls.__bases__:
            cls.members = {}
        else:
            cls.members[cls.model_fields["type"].default] = cls
