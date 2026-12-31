import logging
from typing import Self

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from pydantic import Field, PrivateAttr

from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from parcoblatta.utils.decorators import json_or_string

from ..base import Node

logger = logging.getLogger(__name__)

def _log_delivery(err, msg) -> None:
    if err is not None:
        logger.error("delivery to %s failed: %s", msg.topic(), err)
    else:
        logger.debug("delivered to %s[%s]@%s", msg.topic(), msg.partition(), msg.offset())

class KafkaNode(Node):
    """ consume `topic` until interrupted, or produce each record to every `topic`

    Source: yields `Record(value, {"topic", "partition", "offset", "key"})`; values that aren't
    UTF-8 stay `bytes`. Uses `group_id` and `offset_reset`.

    Sink: non-`str` content is sent as JSON. Uses `client_id`.
    """
    bootstrap_servers: AutoList[str] = Field(default_factory=lambda: ["kafka:9092"])
    topic: AutoList[str]
    group_id: str = "parcoblatta"
    offset_reset: str = "earliest"
    client_id: str = "parcoblatta"
    _producer: Producer | None = PrivateAttr(default=None)

    def read(self):
        consumer = Consumer({
            "bootstrap.servers": ",".join(self.bootstrap_servers),
            "group.id": self.group_id,
            "auto.offset.reset": self.offset_reset,
        })
        consumer.subscribe(self.topic)
        logger.info("consuming %s from %s as group %s", self.topic, self.bootstrap_servers, self.group_id)
        try:
            while True:
                msg = consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())
                logger.debug("received %s[%s]@%s", msg.topic(), msg.partition(), msg.offset())
                value = msg.value()
                try:
                    value = value.decode("utf-8")
                except UnicodeDecodeError:
                    pass
                yield Record(value, {
                    "topic": msg.topic(),
                    "partition": msg.partition(),
                    "offset": msg.offset(),
                    "key": msg.key(),
                })
        finally:
            logger.info("closing consumer for %s", self.topic)
            consumer.close()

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
        if self._producer is None:
            raise TypeError("cannot produce from kafka source")
        for topic in self.topic:
            self._producer.produce(topic, value=record.encode("utf-8"), on_delivery=_log_delivery)
        self._producer.poll(0)
