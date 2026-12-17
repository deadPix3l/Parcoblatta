from parcoblatta.flow import Flow
from parcoblatta.flow.source import files
from parcoblatta.flow.transform import treesitter
from parcoblatta.flow.sink import stdout

flow = Flow(
    sources=[files("src/**/*.py")],
    transforms=[treesitter("functions.scm", language="python")],
    sinks=[stdout()],
)
flow.run()
