import subprocess
from parcoblatta.flow import Flow
from parcoblatta.flow.sink import kafka

# subprocess as source — git log lines fed directly into pipeline
git_log = subprocess.run(
    ["git", "log", "--oneline", "-100"],
    capture_output=True, text=True
).stdout.splitlines()

flow = Flow(
    sources=[git_log],
    transforms=[str.strip],
    sinks=[kafka(broker="kafka:9092", topic="git.commits")],
)
flow.run()
