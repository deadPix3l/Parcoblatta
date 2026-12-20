from pydantic import BaseModel

from parcoblatta.flow.validators.infer import InferDescriminatorMeta

class Sink(BaseModel, metaclass=InferDescriminatorMeta):
    pass

class StdoutSink(Sink):
    pass

