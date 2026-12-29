
from itertools import groupby

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record

from ..base import Node


class GroupByNode(ScalarModel, Node):
    """ groups events by a metadata key

    Only neighbours are grouped, unless `sort: true`: that reads every record first, and sorts them
    by the key. Records without the key are grouped under None, and sort last.
    """
    key: str
    sort: bool = False

    def _key(self, record: Record):
        return record.meta.get(self.key)

    def stream(self, records):
        if self.sort:
            # None can't be compared to other values
            records = sorted(records, key=lambda r: (self._key(r) is None, self._key(r)))
        for k, chunk in groupby(records, key=self._key):
            chunk = list(chunk)  # it can only be read once
            yield Record(
                [r.content for r in chunk],
                meta = {
                    "items": [r.meta for r in chunk],
                    self.key: k
                },
            )
