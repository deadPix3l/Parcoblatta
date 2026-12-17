from parcoblatta.flow import Flow
from parcoblatta.flow.source import files
from parcoblatta.flow.transform import treesitter, llm
from parcoblatta.flow.sink import stdout, file_sink, kafka

flow = Flow(
    sources=[files("src/**/*.py")],
    transforms=[
        treesitter("functions.scm", language="python"),
        llm(model="gpt-4o", prompt_file="review.j2"),
    ],
    sinks=[
        stdout(),
        file_sink("results.jsonl"),
        kafka(broker="kafka:9092", topic="function.reviews"),
    ],
)
flow.run()
