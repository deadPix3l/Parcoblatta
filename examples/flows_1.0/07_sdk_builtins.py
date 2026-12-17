from parcoblatta.flow import Flow
from parcoblatta.flow.source import files
from parcoblatta.flow.sink import file_sink

# str.splitlines is a valid transform — splits each file into lines
flow = Flow(
    sources=[files("logs/*.log")],
    transforms=[str.splitlines],
    sinks=[file_sink("lines.txt")],
)
flow.run()
