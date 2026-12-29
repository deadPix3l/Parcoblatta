""" the flows people copy must load; nothing is run """
import re
from pathlib import Path

import pytest

from parcoblatta.flow.base import Flow

ROOT = Path(__file__).parent.parent
EXAMPLES = sorted(ROOT.glob("examples/**/*.yml"))
# only complete flows: other blocks show one section, or include files that don't exist
README = [
    block for block in re.findall(r"^```yaml\n(.*?)^```", (ROOT / "README.md").read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    if re.search("^source:", block, re.MULTILINE) and re.search("^sink:", block, re.MULTILINE) and "!include" not in block
]


def test_examples_are_found():
    assert EXAMPLES
    assert README


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_loads(path):
    Flow.from_yaml(path)


@pytest.mark.parametrize("block", README)
def test_readme_flow_loads(block):
    Flow.model_validate_yaml(block)
