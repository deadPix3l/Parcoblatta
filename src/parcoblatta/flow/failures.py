""" keep a flow running when one record fails, without hiding that it did """
import logging
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from .record import Record

logger = logging.getLogger(__name__)


class FlowStopped(Exception):
    """ too many failures in a row, or a failure that could not be written to the `errors` sinks """


@dataclass
class Failures:
    """ the failures of one run

    `limit` is how many times in a row one node may fail; None is no limit.
    """
    sinks: list
    limit: int | None
    total: int = 0
    _in_a_row: Counter = field(default_factory=Counter)

    def succeeded(self, node) -> None:
        self._in_a_row[id(node)] = 0

    def failed(self, node, record: Record, error: Exception) -> None:
        self.total += 1
        self._in_a_row[id(node)] += 1
        message = f"{type(error).__name__}: {error}"
        where = f" on {record.meta['file']}" if "file" in record.meta else ""
        logger.error("%s failed%s: %s", node.type, where, message)
        logger.debug("traceback:", exc_info=error)

        failure = {"node": node.type, "error": message, "content": record.content, "meta": record.meta}
        for sink in self.sinks:
            try:
                sink.write_record(Record(failure, record.meta))
            except Exception as e:
                raise FlowStopped(f"could not write a failure to {sink.type}: {type(e).__name__}: {e}") from e
        if self._in_a_row[id(node)] == self.limit:
            raise FlowStopped(f"{node.type} failed {self.limit} time(s) in a row, the last with {message}") from error


_current: ContextVar[Failures | None] = ContextVar("failures", default=None)


@contextmanager
def collect(failures: Failures) -> Iterator[Failures]:
    """ inside this, `attempt` reports to `failures` """
    token = _current.set(failures)
    try:
        yield failures
    finally:
        _current.reset(token)


@contextmanager
def attempt(node, record: Record) -> Iterator[None]:
    """ `node` handles `record` in this block; an error is reported and the flow goes on

    Outside of a running flow, errors are raised as usual.
    """
    failures = _current.get()
    try:
        yield
    except FlowStopped:
        raise
    except Exception as e:
        if failures is None:
            raise
        failures.failed(node, record, e)
    else:
        if failures is not None:
            failures.succeeded(node)
