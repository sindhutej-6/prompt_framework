# prompt-engine

A reusable, production-oriented Python framework for managing and rendering LLM prompts, built on **Pydantic** (schema validation) and **Jinja2** (templating).

It treats prompts as versioned configuration assets (YAML/JSON files) instead of hardcoded f-strings, so prompt authors can iterate without touching application code, and so every template is validated the moment it's loaded — not the moment it's rendered in production.

> This library only builds and validates prompt *strings*. It never calls an LLM API and requires no API keys.

---

## Table of Contents

- [Architecture](#architecture)
- [Installation](#installation)
- [Quickstart](#quickstart)
- [The Template Schema](#the-template-schema)
- [Loading Templates](#loading-templates)
- [Rendering Templates](#rendering-templates)
- [Error Handling](#error-handling)
- [Prompt Chaining](#prompt-chaining)
- [Template Library](#template-library)
- [Project Layout](#project-layout)
- [Running the Demo](#running-the-demo)
- [Testing](#testing)

---

## Architecture

The framework is a small pipeline with a strict separation of concerns:

```
templates/*.yaml|json                       (Storage Layer)
        │
        ▼
  TemplateLoader           reads files, parses YAML/JSON → dict
        │
        ▼
  PromptTemplate (Pydantic)  validates dict → typed model
        │
        ▼
  RenderEngine (Jinja2)     validated model + runtime vars → prompt string
        │
        ▼
  PromptChain (optional)    threads output of step N into step N+1's inputs
```

Each layer only knows about the layer directly below it:

| Module | Responsibility |
|---|---|
| `schema.py` | Defines `PromptTemplate`, the single source of truth for a valid template file. |
| `loader.py` | Walks a directory, parses `.yaml`/`.yml`/`.json` files, validates each against the schema, and builds a name-keyed registry. Bad files are logged and skipped (unless `strict=True`). |
| `engine.py` | Performs a pre-flight check that every declared `input_variable` was supplied, then compiles and renders the Jinja2 template string. |
| `chaining.py` | Executes an ordered list of templates, merging each step's (simulated) output into the state available to the next step. |
| `exceptions.py` | Domain-specific exceptions (`MissingVariableError`, `TemplateLoadError`, `TemplateNotFoundError`) so callers never have to catch raw `KeyError`/`ValidationError`/`UndefinedError`. |

---

## Installation

Requires Python 3.9+.

```bash
git clone https://github.com/your-username/prompt-framework.git
cd prompt-framework

python -m venv .venv
source .venv/bin/activate      # on Windows: .venv\Scripts\activate

pip install -e .
```

This installs `pydantic`, `Jinja2`, and `PyYAML` as declared in `pyproject.toml`.

For running tests:

```bash
pip install -e ".[dev]"
```

---

## Quickstart

```python
from prompt_engine import TemplateLoader, RenderEngine

loader = TemplateLoader("templates/")
templates = loader.load_all()

engine = RenderEngine()

prompt = engine.render(
    templates["zero_shot_summary"],
    text="Long article text here...",
    max_sentences=2,
)

print(prompt)
```

---

## The Template Schema

Every template file must validate against `prompt_engine.schema.PromptTemplate`:

```python
class PromptTemplate(BaseModel):
    name: str                      # unique identifier, used as the registry key
    description: str               # human-readable purpose of the prompt
    input_variables: List[str]     # every variable required at render time
    template: str                  # the Jinja2 prompt string

    # Optional metadata (not required by the core engine):
    pattern: Optional[str] = None  # e.g. "zero-shot", "few-shot", "chain-of-thought"
    tags: List[str] = []
```

Example YAML file:

```yaml
name: zero_shot_summary
description: Summarizes text in N sentences with no examples given.
pattern: zero-shot
input_variables:
  - text
  - max_sentences
template: |
  Summarize the following text in no more than {{ max_sentences }} sentences.

  Text:
  """
  {{ text }}
  """

  Summary:
```

If a file is missing a required field, or a field has the wrong type, Pydantic raises a `ValidationError` at load time (wrapped by the loader into a warning-and-skip, or a hard `TemplateLoadError` in strict mode) — never at render time in production.

---

## Loading Templates

```python
from prompt_engine import TemplateLoader

loader = TemplateLoader("templates/")

# Lenient mode (default): invalid files are logged and skipped.
templates = loader.load_all()

# Strict mode: the first invalid file raises immediately.
templates = loader.load_all(strict=True)

# Look up a single template by name:
tmpl = loader.get("zero_shot_summary")
```

The loader supports both `.yaml`/`.yml` and `.json` files in the same directory.

---

## Rendering Templates

```python
from prompt_engine import RenderEngine

engine = RenderEngine()
prompt_string = engine.render(templates["few_shot_sentiment"],
    examples=[
        {"text": "I loved it!", "sentiment": "Positive"},
        {"text": "Terrible experience.", "sentiment": "Negative"},
    ],
    target_text="It was fine, I guess.",
)
```

Internally, `render()`:

1. Runs a **pre-flight check** — every name in `template.input_variables` must be a key in the supplied kwargs.
2. Compiles `template.template` with a Jinja2 `Environment` configured with `StrictUndefined` (a safety net that also catches any variable referenced in the Jinja body but never declared in `input_variables`).
3. Renders and returns the final string.

---

## Error Handling

```python
from prompt_engine import MissingVariableError

try:
    engine.render(templates["zero_shot_translation"], source_text="Good morning!")
    # 'target_language' was never supplied
except MissingVariableError as exc:
    print(exc)
    # Template 'zero_shot_translation' requires variable 'target_language' which was not provided.
```

`MissingVariableError` also exposes structured attributes for programmatic handling:

```python
exc.template_name        # "zero_shot_translation"
exc.missing_variables    # ["target_language"]
```

Other exceptions you may encounter:

- `TemplateLoadError` — a file failed to parse or validate (in `strict=True` mode, or when raised internally).
- `TemplateNotFoundError` — raised by `loader.get(name)` if the name isn't in the registry.
- `PromptEngineError` — base class for all of the above; also raised for Jinja2 syntax errors in a template string.

---

## Prompt Chaining

`PromptChain` renders a sequence of templates, feeding each step's (simulated) output into the next step's state:

```python
from prompt_engine import PromptChain

chain = PromptChain(engine)

results = chain.execute_chain(
    templates=[templates["zero_shot_summary"], templates["few_shot_sentiment"]],
    initial_inputs={"text": "...", "max_sentences": 1, "examples": [...], "target_text": "..."},
)

for step in results:
    print(step.template_name, "->", step.output)
```

Each step produces a `ChainStepResult` with `rendered_prompt`, `output`, `output_key` (e.g. `"step_1_output"`), and a `state_snapshot` dict showing the accumulated state at that point.

By default, `PromptChain` never calls a real LLM. Its built-in `simulate_fn` just echoes a short derivative of the rendered prompt, which is enough to prove that state correctly threads from one step to the next. Pass your own `simulate_fn=my_llm_call` to plug in real behavior.

---

## Template Library

The `templates/` directory contains 10 templates, two for each of five prompting patterns:

| Pattern | Files |
|---|---|
| Zero-shot | `zero_shot_summary.yaml`, `zero_shot_translation.yaml` |
| Few-shot | `few_shot_sentiment.yaml`, `few_shot_entity_extraction.json` |
| Chain-of-Thought | `cot_math_word_problem.yaml`, `cot_logical_deduction.yaml` |
| Role-based | `role_based_expert_advisor.yaml`, `role_based_code_reviewer.json` |
| Structured Output | `structured_output_json_profile.yaml`, `structured_output_json_action_items.json` |

---

## Project Layout

```
prompt-framework/
├── pyproject.toml
├── src/
│   └── prompt_engine/
│       ├── __init__.py
│       ├── schema.py
│       ├── loader.py
│       ├── engine.py
│       ├── chaining.py
│       └── exceptions.py
├── templates/            # 10 example YAML/JSON templates
├── tests/                # pytest test suite
├── examples.py           # runnable end-to-end demonstration
└── README.md
```

---

## Running the Demo

```bash
python examples.py
```

This loads every template, renders one example of each pattern, deliberately triggers `MissingVariableError` to prove validation works, and runs a two-step prompt chain, printing the state progression to the console.

---

## Testing

```bash
pip install -e ".[dev]"
pytest
```
