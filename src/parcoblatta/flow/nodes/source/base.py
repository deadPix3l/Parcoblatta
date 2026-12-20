from pydantic import BaseModel

from parcoblatta.flow.validators.infer import InferDescriminatorMeta

class Source(BaseModel, metaclass=InferDescriminatorMeta):
    pass

class StdinSource(Source):
    pass

