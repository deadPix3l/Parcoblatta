from pydantic import BaseModel

from parcoblatta.flow.validators.infer import InferDescriminatorMeta

class Transform(BaseModel, metaclass=InferDescriminatorMeta):
    pass

