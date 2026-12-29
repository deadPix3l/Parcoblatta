from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from ..base import Node
from itertools import groupby

class GroupByNode(ScalarModel, Node):
    """ groups events by a metadata key """
    key: str
    sort: bool = False

    def stream(self, records):
        for k, chunk in groupby(
            sorted(records) if self.sort else records,
            key=lambda x: x.meta.get(self.key, None),
        ):
            yield Record(
                [r.content for r in chunk],
                meta = {
                    "items": [r.meta for r in chunk],
                    self.key: k
                },
            )
