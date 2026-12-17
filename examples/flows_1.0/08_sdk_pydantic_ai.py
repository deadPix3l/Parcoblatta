from pydantic_ai import Agent
from parcoblatta.flow import Flow
from parcoblatta.flow.source import files
from parcoblatta.flow.transform import treesitter
from parcoblatta.flow.sink import kafka

agent = Agent(
    model="claude-opus-4-6",
    system_prompt="You are a code reviewer. Be terse.",
)

flow = Flow(
    sources=[files("src/**/*.py")],
    transforms=[
        treesitter("functions.scm", language="python"),
        agent,
    ],
    sinks=[kafka(broker="kafka:9092", topic="reviews")],
)
flow.run()
