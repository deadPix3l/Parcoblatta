from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from .base import Transform

def _rewrap(chunks):
    for chunk in chunks:
        yield Record([r.content for r in chunk], {"items": [r.meta for r in chunk]})

class BatchTransform(ScalarModel, Transform):
    """ group records into lists of `size`, or one list without it

    `[a, b, c, d, e]` with size 2 -> `[a, b], [c, d], [e]`; without a size -> `[a, b, c, d, e]`

    Without a size, every record is held in memory and nothing is emitted until the source
    ends; set one for sources that never end (e.g. `kafka`). An empty stream emits nothing.
    Each batch is `Record([contents...], {"items": [metas...]})`.
    """
    size: int | None = Field(default=None, gt=0)


    def stream(self, records):
        chunks = batched(records, self.size) if self.size else filter(None, [tuple(records)])
        yield from _rewrap(chunks)

from itertools import groupby

class GroupByTransform(ScalarModel, Transform):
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
