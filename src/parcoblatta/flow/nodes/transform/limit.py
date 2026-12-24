from itertools import batched
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from .base import Transform

from itertools import islice

import logging

logger = logging.getLogger(__name__)

class LimitTransform(ScalarModel, Transform):
    """ stop iterating after at max `count` events """

    count: int = Field(ge=0)
    start: int = Field(default=0, ge=0)

    def stream(self, records):
        return islice(
            records,
            self.start,
            self.count + self.start
        )

class RateLimitTransform(ScalarModel, Transform):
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
            yield record

