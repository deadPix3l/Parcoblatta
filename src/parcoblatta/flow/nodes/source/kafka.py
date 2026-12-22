import logging

from confluent_kafka import Consumer, KafkaError, KafkaException
from pydantic import Field

from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from .base import Source

logger = logging.getLogger(__name__)

class KafkaSource(Source):
    """ consume `topic` until interrupted; yields `Record(value, {"topic", "partition", "offset", "key"})`; values that aren't UTF-8 stay `bytes` """
    bootstrap_servers: AutoList[str] = Field(default_factory=lambda: ["kafka:9092"])
    topic: AutoList[str]
    group_id: str = "parcoblatta"
    offset_reset: str = "earliest"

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
