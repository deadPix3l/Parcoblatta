from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Record:
    """ what flows between nodes: `content` plus metadata that rides along

    Derive new records with `dataclasses.replace(record, content=...)` so meta is kept.
    Treat `meta` as read-only: derived records share the same dict.
    """
    content: Any
    meta: dict = field(default_factory=dict)
