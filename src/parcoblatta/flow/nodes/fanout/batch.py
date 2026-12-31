from itertools import batched

from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record

from ..base import Node


def _rewrap(chunks):
    for chunk in chunks:
        yield Record([r.content for r in chunk], {"items": [r.meta for r in chunk]})

class BatchNode(ScalarModel, Node):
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


class UnbatchNode(Node):
    """ undo `batch`, `window` or `groupby`: each item is a record again, with its own meta

    Meta set on the batch since, e.g. by `keep`, is added to every item, and wins over the item's
    own. So this shows every record all of them:
        [batch: , keep: all, unbatch: ]
    The content may have changed, but must still be a list with one entry per item. To split any
    other list, use `jq: .[]`.
    """

    def transform_record(self, record):
        meta = dict(record.meta)
        items = meta.pop("items", None)
        if items is None:
            raise ValueError("not a batch: there is no `items` in its meta")
        if not isinstance(record.content, list) or len(record.content) != len(items):
            raise ValueError(f"the content is no longer a list of the batch's {len(items)} item(s)")
        for content, item in zip(record.content, items):
            yield Record(content, {**item, **meta})
