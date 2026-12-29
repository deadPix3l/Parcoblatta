from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from ..base import Node

from itertools import islice
from time import sleep

import logging

logger = logging.getLogger(__name__)

class LimitNode(ScalarModel, Node):
    """ stop iterating after at max `count` events

    With `drain: true`, the rest are still read and discarded, so an earlier `sink` gets every
    record. Earlier steps (e.g. `llm`) run on all of them, and an endless source never finishes.
    """

    count: int = Field(ge=0)
    start: int = Field(default=0, ge=0)
    drain: bool = False

    def stream(self, records):
        records = iter(records)
        yield from islice(
            records,
            self.start,
            self.count + self.start
        )
        if self.drain:
            for _ in records:
                pass

class RateLimitNode(ScalarModel, Node):
    """ slow down events to prevent timeouts or errors """

    seconds:        float = Field(default=0, ge=0)
    minutes:        float = Field(default=0, ge=0)
    hours:          float = Field(default=0, ge=0)
    milliseconds:   float = Field(default=0, ge=0)

    def stream(self, records):
        wait_time = (
            (self.seconds) +
            (self.minutes * 60) +
            (self.hours * 3600) +
            (self.milliseconds * 0.001)
        )

        it = iter(records)
        yield next(it)
        for record in it:
            logger.info("sleeping for %f seconds" % wait_time)
            sleep(wait_time)
            yield record

