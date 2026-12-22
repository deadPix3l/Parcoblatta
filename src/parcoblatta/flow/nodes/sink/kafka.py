import logging
from typing import Self

from confluent_kafka import Producer
from pydantic import Field, PrivateAttr

from parcoblatta.utils.decorators import json_or_string
from parcoblatta.flow.validators.list import AutoList
from .base import Sink

logger = logging.getLogger(__name__)

def _log_delivery(err, msg) -> None:
    if err is not None:
        logger.error("delivery to %s failed: %s", msg.topic(), err)
    else:
        logger.debug("delivered to %s[%s]@%s", msg.topic(), msg.partition(), msg.offset())

class KafkaSink(Sink):
    """ produce each record to every `topic`; non-`str` content is sent as JSON """
    bootstrap_servers: AutoList[str] = Field( default_factory=lambda: ["kafka:9092"])
    topic: AutoList[str]
    client_id: str = "parcoblatta"
    _producer: Producer | None = PrivateAttr(default=None)

    def __enter__(self) -> Self:
        self._producer = Producer({
            "bootstrap.servers": ",".join(self.bootstrap_servers),
            "client.id": self.client_id,
        })
        logger.info("producing to %s on %s", self.topic, self.bootstrap_servers)
        return self

    def __exit__(self, *exc) -> None:
        if self._producer is not None:
            self._producer.flush()
            self._producer = None

    @json_or_string
    def write(self, record: str) -> None:
        for topic in self.topic:
            self._producer.produce(topic, value=record.encode("utf-8"), on_delivery=_log_delivery)
        self._producer.poll(0)
