from functools import wraps

def json_or_string(f):
    @wraps(f)
    def wrapper(self, *args, **kwargs):
        args = (i if isinstance(i, str) else json.dumps(i, default=str) for i in args)
        return f(self, *args, **kwargs)
    return wrapper
