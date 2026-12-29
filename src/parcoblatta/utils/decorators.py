from functools import wraps
from json import dumps


def json_or_string(f):
    @wraps(f)
    def wrapper(self, *args, **kwargs):
        args = (i if isinstance(i, str) else dumps(i, default=str) for i in args)
        return f(self, *args, **kwargs)
    return wrapper
