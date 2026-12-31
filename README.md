
![Parcoblatta Logo](https://raw.githubusercontent.com/deadPix3l/parcoblatta/master/doc/images/logo.png)

# Parcoblatta

![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![Ruff](https://raw.githubusercontent.com/deadPix3l/Parcoblatta/badges/master/ruff.svg)
![Mypy](https://raw.githubusercontent.com/deadPix3l/Parcoblatta/badges/master/mypy.svg)
![Wily](https://raw.githubusercontent.com/deadPix3l/Parcoblatta/badges/master/wily.svg)

- (n) A Pennsylvania Wood Cockroach
- (n) A not so obvious and definitely over-reaching pun (tree(sitter) + roach (Kafka's "The Metamorphosis"))
- (this) a structural code search tool for kicking off focused pipelines


> [!important]
> Don't do 100 things in 1 bloated session, do 1 thing in 100 focused sessions

> [!caution]
> This is a quality tool, not an efficiency one. Sending the same prompt 100 times is NOT token efficient!
> Tokens are cheap enough, but if you're worried about it, look elsewhere, this can get expensive on large flows.
> Prefer non-AI steps or local models for large flows

## Purpose

I noticed many of my prompts were vague "refactor the codebase", or employed a for-each statement "for each function, do ...", which usually led to:
- "finding files"
- 5 tool calls, grep, find, some complex minimized python os.walk nonsense
- "there are 100 functions"
- 3 good refactors
- "oh wait, maybe i should ..."
- 5 tool calls
- [COMPACTING]
- "ive done the first batch of 10, would you like me to continue?"
- "YES! I SAID DO ALL!"
- "\<thinking\> the user is frustrated\</thinking\>"

Ive come to the conclusion that the issue is one prompt doing the same thing 100 times in one session.
Ive decided the answer is one prompt, templatized, sent 100 times with only the neccesary context, doing 1 thing, in 100 sessions.

If that sounds like the solution to your problems, then read on! if that sounds like not what you need, this tool may still hold some value for you, but you're probably beter served by redpanda-connect, dbt, airflow, or another proper ETL tool.

Parcoblatta can be used without ai or against non-code inputs,
but the integrations with `pydantic_ai` and `treesitter` are its' standout features, and if you need neither,
an ETL tool will almost certainly handle much higher throughput and have better support.
I'm not going to convince you to use something thats not right for you.

For the longer rant, see [WHY.md](./WHY.md).
For concrete examples, see [USES.md](./USES.md) or [examples/flows_1.0](./examples/flows_1.0)

## What it is for

Parcoblatta turns this:

```text
read the repo, find all the places where this pattern happens, and then...
```

into this:

```text
source (files, git, GitHub, HTTP, Kafka, stdin)
  -> transforms (Tree-sitter, ast-grep, grep, jq, templates, shell commands, HTTP, LLMs)
  -> sinks (files, patches, stdout, HTTP, Kafka)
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
pip install parcoblatta[wasm] # if loading plugins using the `extism` transform
pip install parcoblatta[astgrep] # for the `astgrep` transform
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
      query: |
        (function_definition
          name: (identifier) @name
        ) @function

sink:
  file: functions.jsonl
```

Records go through the transforms in order, and every sink gets every resulting record.
Every transform takes in one record and can yield 0-many records, and capable of being 1-1 conversions, filters, or fan-out expansion.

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

Records also carry metadata, such as the file they came from. Set `meta: true` on a sink to write `{"meta": {...metadata}, "content": ...}` instead of just the content:

```yaml
sink:
  file:
    path: functions.jsonl
    meta: true
```

To write records partway through a flow, use `sink` as a transform. It takes the same value as the `sink` section, and passes each record on unchanged:

```yaml
transform:
  - treesitter: (function_definition) @function
  - sink:
      file: functions.jsonl
  - render: "Review this function: {{ content.text }}"
```

`limit` stops the whole flow once it has enough records, so a `sink` before it only gets the records read up to then. Set `drain: true` to read the rest anyway:

```yaml
transform:
  - sink:
      file: all.jsonl
  - limit:
      count: 5
      drain: true
```

Use `filter` to drop records that don't meet a condition. It is a Jinja expression that sees `content` and `meta`:

```yaml
transform:
  - treesitter: (function_definition) @function
  - filter: content.line > 100 and "test" not in meta.file | string
```

Use `if` to run different transforms on different records. Without `else`, records that don't meet the condition pass through unchanged:

```yaml
transform:
  - treesitter: (function_definition) @function
  - if:
      condition: content.text | length > 2000
      then:
        - llm: anthropic:claude-opus-5-5
      else:
        - llm: anthropic:claude-haiku-5-5
```

Use `match` to pick transforms by a value. `value` is an expression like in `filter`, and each case is a value it can equal; without `else`, records that match no case pass through unchanged:

```yaml
transform:
  - match:
      value: meta.file.suffix
      cases:
        .py:
          - treesitter: (function_definition) @function
        .md:
          - llm: anthropic:claude-haiku-5-5
      else:
        - limit: 10
```

Use `repeat` to run the same transforms several times, each round on the output of the one before:

```yaml
transform:
  - repeat:
      times: 3
      do:
        - llm:
            model: anthropic:claude-haiku-5-5
            prompt: "Make this clearer and shorter: {{ content }}"
```

A `sink` inside `do` gets the records of every round.

Use `batch` to collect records into a list, and `unbatch` to split it again. Each record gets its own `meta` back, plus anything saved on the batch, so this shows every record all the others:

```yaml
transform:
  - batch:
  - keep: all
  - unbatch:
  - render: "{{ content }} is one of {{ meta.all | length }}"
```

Use `!env NAME` to read a value from an environment variable, or `{env: NAME}` inside a quoted `!env` string to fill in part of one. Loading fails if a variable is not set:

```yaml
source:
  http:
    url: !env EVENTS_URL
    headers:
      Authorization: !env "Bearer {env: API_KEY}"
```

`--dry-run` prints the resolved values, secrets included.

Use `!include` to put another YAML file's contents in place of a value. The path is relative to the file it is written in, and a list included inside a list becomes part of that list:

```yaml
source: !include sources/python.yml

transform:
  - !include shared_steps.yml
  - limit: 10

sink:
  stdout:
```

More flows are in [examples/flows_1.0](./examples/flows_1.0). One of them, [06_town_square.yml](./examples/flows_1.0/06_town_square.yml), combines `repeat`, `batch` and `unbatch` to simulate a group of people arguing about the news.

## Nodes

you can view the available nodes using:
```sh
parcoblatta flow --list-nodes
```

## When a record fails

A record that fails, such as one with invalid JSON or an LLM request that ran out of retries, is logged and skipped, and the flow goes on. If anything failed, `parcoblatta flow` exits with status 1 at the end. Add `errors` to keep the failed records; it takes the same sinks as `sink`:

```yaml
source:
  file: data/*.json

transform:
  - json: decode

sink:
  stdout:

errors:
  file: failed.jsonl
```

Each failure is `{node, error, content, meta}`, where `content` is what the failing step was given.

If one step fails 10 times in a row, something bigger is probably wrong, such as an expired API key, and the flow stops. Set `max_consecutive_failures` to another number, or to `null` to never stop. An error in a source always stops the flow, except for a failed `http` request.

## Git history

The `git` source reads a local repo or a URL. It yields the files at `ref`, or with `output: commits`, its history:

```yaml
source:
  git:
    repo: .
    output: commits
    ref: main..HEAD

transform:
  - render: |
      Review this commit: {{ content.message }}

      {{ content.patch }}

sink:
  stdout:
```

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

`model` is a [pydantic-ai](https://ai.pydantic.dev/) `provider:model` name. It's required; without a `prompt`, the content is sent as is, so `llm: openai:gpt-4o` is enough after a `render`. OpenAI and Anthropic support is installed by default. API keys come from the provider's usual environment variable, such as `OPENAI_API_KEY`. Each record is one request, so narrow the source before pointing this at a big repo.

Add `cache: true` to reuse replies when you run a flow again. Only records whose prompt or `spec` changed are sent to the model. Replies are saved as plain text in `~/.cache/parcoblatta/llm` (or under `$XDG_CACHE_HOME`), and expire 30 days after they were saved; the next cached run deletes them. Use `cache: {expiry: 7d}` for a different limit.

To get data instead of text, give `spec` an `output_schema` (a JSON Schema). The reply becomes the content as a dict, so later steps can use its fields:

```yaml
source:
  file: src/**/*.py

transform:
  - treesitter: (function_definition) @function
  - keep: function
  - llm:
      model: openai:gpt-4o
      prompt: |
        Review this function for bugs.

        {{ content.text }}
      spec:
        output_schema:
          type: object
          properties:
            severity: {type: string, enum: [none, low, high]}
            summary: {type: string}
          required: [severity, summary]
  - filter: content.severity == "high"
  - render: "{{ meta.file }}:{{ meta.function.line }} {{ content.summary }}"

sink:
  stdout:
```

The reply replaces the content, so `keep` saves the function for the last step.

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

## History
Parcoblatta started as a treesitter-kafka connector, and then you were forced to use an external tool to take over.
The intent was to gain fast leverage of the large ecosystem of tooling, and use redpanda-connect to connect to LLMs.
It has evolved into so much more, however, this simple flow is still very much supported, and even encouraged to
take advantage of advanced features not available here.

The new Parcoblatta contains a myriad of sources, sinks, transforms, and even a plugin system to support custom behavior, either in python, or any WASM supported language!

I still dont claim this to be perfect. If you find a bug, or want a new source/sink/transform implemented, please open an issue, or even better a PR! Contributions extremely welcome. (although slop will be rejected!)


Only the Python grammar is installed by default. For another language, install its `tree-sitter-<language>` package and set `language`.

If you were hoping for non-Python-centric queries, sorry, ask an LLM I guess.
Or better yet, learn Tree-sitter's scheme-like query syntax. It's not hard, and it's worth it.
