# Parcoblatta

![Parcoblatta Logo](./doc/images/logo.png)

- (n) A Pennsylvania Wood Cockroach
- (n) A not so obvious and definitely over-reaching pun (tree(sitter) + roach (Kafka's "The Metamorphosis"))
- (this) a structural code search tool for kicking off focused pipelines

Given a codebase, Parcoblatta runs user-provided Tree-sitter queries and publishes the matches to JSONL files, stdout, or Kafka topics.

That sounds boring. Good.

The point is to use deterministic structural queries to find the exact code you care about, then hand that bounded slice to whatever comes next: a linter, a script, a GNU tool, a queue, a dashboard, or an agent that badly needs less room to wander.

For the longer rant, see [WHY.md](./WHY.md).
For concrete examples, see [USES.md](./USES.md).

## What it is for

Parcoblatta turns this:

```text
read the repo, find all the places where this pattern happens, and then...
```

into this:

```text
source (files, GitHub, HTTP, Kafka, stdin)
  -> transforms (Tree-sitter, grep, jq, templates, shell commands, LLMs)
  -> sinks (files, stdout, Kafka)
```

It is especially useful when the downstream worker is an AI coding agent. Agents are much better when the task is already boxed in:

- review this function
- fix this capture
- explain this class
- reject this bad pattern
- generate a test for this one scope
- validate that this exact structural issue is gone

Tree-sitter chooses the scope. Parcoblatta packages it. The agent, script, or human gets a small thing to deal with.

## Install

```bash
pip install parcoblatta
```

Requires Python 3.12+.

## Usage

Write a starter flow, check that it parses, then run it:

```bash
parcoblatta init
parcoblatta flow --dry-run flow.yml
parcoblatta flow flow.yml
```

A flow has one or more sources, optional transforms, and one or more sinks:

```yaml
source:
  file: src/**/*.py

transform:
  - treesitter:
      language: python
      query: |
        (function_definition
          name: (identifier) @name
        ) @function

sink:
  file: functions.jsonl
```

Records go through the transforms in order, and every sink gets every resulting record.

Each Tree-sitter match becomes one record. Strings are written as is, anything else as JSON, so this flow writes one JSON object per line:

```json
{
  "query": "inline:0",
  "pattern": 0,
  "text": "def main() -> None: ...",
  "line": 17,
  "captures": {"function": "def main() -> None: ...", "name": "main"}
}
```

(Wrapped here for reading.)

Records also carry metadata, such as the file they came from. Set `meta: true` on a sink to write `{...metadata, "content": ...}` instead of just the content:

```yaml
sink:
  file:
    path: functions.jsonl
    meta: true
```

More flows are in [examples/flows_1.0](./examples/flows_1.0).

## Nodes

Sources:

| Name | What it reads |
| --- | --- |
| `file` | files, directories, or globs |
| `github` | files from a shallow clone of `owner/name` |
| `http` | the response from each URL |
| `kafka` | topics, until interrupted |
| `stdin` | all of stdin as one record |
| `text` | inline text |

Transforms:

| Name | What it does |
| --- | --- |
| `treesitter` | one record per query match; `query` is inline, or `query: {file: ...}` for `.scm` files |
| `lines` | split text into lines, or chunks of `n` lines |
| `grep` | keep records that match a regex |
| `jq` | run a jq filter |
| `render` | render Jinja templates |
| `subprocess` | pipe each record through a shell command |
| `extism` | call a sandboxed WASM plugin ([example in Go](./examples/plugins/shout/main.go)); needs `parcoblatta[wasm]` |
| `llm` | send each record to a model; the reply becomes the content |
| `keep` | save the current content in the metadata for later templates |
| `batch` | group records into lists of `size`, or one list without it |
| `window` | sliding windows of `size` records |

Sinks:

| Name | Where it writes |
| --- | --- |
| `file` | one or more files, overwritten on each run |
| `stdout` | stdout |
| `kafka` | one or more topics |

## Prompts and LLMs

`render` and `llm` prompts are Jinja templates that see `content` and `meta`. Use `render` to prepare prompts for some other worker:

```yaml
source:
  file: src/**/*.py

transform:
  - treesitter: (function_definition) @function
  - render: |
      Review this function from {{ meta.file }}:{{ content.line }}.
      Stay inside this scope.

      {{ content.text }}

sink:
  stdout:
```

Or use `llm` to call the model directly:

```yaml
source:
  file: src/**/*.py

transform:
  - treesitter: (function_definition) @function
  - llm:
      model: openai:gpt-4o
      prompt: |
        Review this function for bugs. If it is fine, say so.

        {{ content.text }}

sink:
  file: reviews.txt
```

`model` is a [pydantic-ai](https://ai.pydantic.dev/) `provider:model` name. OpenAI and Anthropic support is installed by default. API keys come from the provider's usual environment variable, such as `OPENAI_API_KEY`. Each record is one request, so narrow the source before pointing this at a big repo.

## Kafka

If you have Kafka or Redpanda listening on `localhost:9092`:

```yaml
source:
  file: src/**/*.py

transform:
  - treesitter: (class_definition) @class

sink:
  kafka:
    bootstrap_servers: localhost:9092
    topic: parcoblatta.matches
```

## Upgrading from 0.6

The flow format is new, and 0.6 configs will not load:

- `parcoblatta run` is now `parcoblatta flow`
- `code` is now `source`, `output` is now `sink`, and `rules` are gone: use one flow file per rule
- `query` is now the `treesitter` transform
- `prompt` is now `render` or `llm`, with Jinja (`{{ content.text }}`) instead of `$compact_text`
- `parcoblatta lint` and its built-in rules are gone

## Why Kafka? Why JSONL?

Kafka is for fan-out, replay, queues, and longer-running pipelines.
JSONL is for when that is obviously too much.

Both are just ways to keep Parcoblatta from becoming a giant swiss-army-knife tool. It finds structural matches and emits events. What happens after that is your business.

## Writing queries

The examples have a few Python queries to get started. The real power begins when you write your own.

Only the Python grammar is installed by default. For another language, install its `tree-sitter-<language>` package and set `language`.

If you were hoping for non-Python-centric queries, sorry, ask an LLM I guess.
Or better yet, learn Tree-sitter's scheme-like query syntax. It's not hard, and it's worth it.
