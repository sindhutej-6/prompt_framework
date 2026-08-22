"""
examples.py
============

Entry-point demonstration script for the prompt_engine framework.

Run with:

    python examples.py

(after installing the package in editable mode: `pip install -e .`)

This script:
  1. Loads every template in templates/ via TemplateLoader.
  2. Prints the names of all successfully loaded templates.
  3. Renders one example of each of the 5 prompting patterns.
  4. Deliberately triggers MissingVariableError to prove validation works.
  5. Executes a multi-step prompt chain and prints the state progression.
"""

from __future__ import annotations

import logging
from pathlib import Path

from prompt_engine import (
    MissingVariableError,
    PromptChain,
    RenderEngine,
    TemplateLoader,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

TEMPLATES_DIR = Path(__file__).parent / "templates"


def _section(title: str) -> None:
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def main() -> None:
    engine = RenderEngine()

    # ------------------------------------------------------------------
    # 1 & 2. Load all templates and list what was found.
    # ------------------------------------------------------------------
    _section("STEP 1: Loading templates from disk")
    loader = TemplateLoader(TEMPLATES_DIR)
    templates = loader.load_all()
    print(f"Loaded {len(templates)} templates:")
    for name in sorted(templates):
        print(f"  - {name} ({templates[name].pattern})")

    # ------------------------------------------------------------------
    # 3. Render one example of each of the 5 patterns.
    # ------------------------------------------------------------------
    _section("STEP 2: Zero-shot example")
    print(
        engine.render(
            templates["zero_shot_summary"],
            text=(
                "The Amazon rainforest produces about 20% of the world's oxygen "
                "and is home to roughly 10% of known species on Earth. Deforestation "
                "has reduced its size by nearly 20% since 1970."
            ),
            max_sentences=2,
        )
    )

    _section("STEP 3: Few-shot example")
    print(
        engine.render(
            templates["few_shot_sentiment"],
            examples=[
                {"text": "I absolutely loved this movie!", "sentiment": "Positive"},
                {"text": "The service was painfully slow.", "sentiment": "Negative"},
            ],
            target_text="The food was okay, nothing special.",
        )
    )

    _section("STEP 4: Chain-of-Thought example")
    print(
        engine.render(
            templates["cot_math_word_problem"],
            problem=(
                "A train leaves the station at 60 mph. Two hours later, a second "
                "train leaves the same station on the same track at 90 mph. How "
                "long after the second train departs does it catch the first?"
            ),
        )
    )

    _section("STEP 5: Role-based example")
    print(
        engine.render(
            templates["role_based_expert_advisor"],
            persona_description="a senior cybersecurity consultant with 15 years of experience",
            audience="a small business owner with no technical background",
            task="Explain, in plain language, why they should enable multi-factor authentication.",
        )
    )

    _section("STEP 6: Structured Output example")
    print(
        engine.render(
            templates["structured_output_json_profile"],
            source_text=(
                "Maria Alvarez is a 34-year-old software architect based in Austin, Texas."
            ),
        )
    )

    # ------------------------------------------------------------------
    # 4. Deliberately trigger MissingVariableError.
    # ------------------------------------------------------------------
    _section("STEP 7: Validation failure demonstration")
    try:
        engine.render(templates["zero_shot_translation"], source_text="Good morning!")
        # target_language intentionally omitted above.
    except MissingVariableError as exc:
        print(f"Caught expected error: {exc}")

    # ------------------------------------------------------------------
    # 5. Execute a multi-step prompt chain.
    # ------------------------------------------------------------------
    _section("STEP 8: Prompt chaining demonstration")
    chain = PromptChain(engine)

    # Step 1 summarizes a document; step 2 (few-shot) classifies the
    # sentiment of that summary, proving state flows step 1 -> step 2.
    chain_templates = [
        templates["zero_shot_summary"],
        templates["few_shot_sentiment"],
    ]

    initial_inputs = {
        "text": (
            "Our quarterly earnings report shows record revenue growth, but "
            "rising operational costs and a competitive market have investors "
            "cautious about long-term profitability."
        ),
        "max_sentences": 1,
        "examples": [
            {"text": "Sales are booming and morale is high.", "sentiment": "Positive"},
            {"text": "We are losing customers rapidly.", "sentiment": "Negative"},
        ],
    }

    # The second template needs 'target_text', which isn't in initial_inputs.
    # We inject it manually here to point at step 1's output, demonstrating
    # how a real application would wire chain outputs into later inputs.
    initial_inputs["target_text"] = None  # placeholder, overwritten by chain logic below

    # Because PromptChain merges `step_N_output` into state automatically,
    # but each template's *own* Jinja variable names are fixed, we render
    # step 1 manually first, then feed its result into step 2's expected
    # `target_text` variable to show a realistic hand-off.
    step1_prompt = engine.render(
        templates["zero_shot_summary"], text=initial_inputs["text"], max_sentences=1
    )
    step1_output = chain.simulate_fn(step1_prompt)
    print(f"[Step 1 rendered prompt]\n{step1_prompt}")
    print(f"[Step 1 simulated output] {step1_output}\n")

    initial_inputs["target_text"] = step1_output
    results = chain.execute_chain(
        [templates["few_shot_sentiment"]],
        initial_inputs={
            "examples": initial_inputs["examples"],
            "target_text": initial_inputs["target_text"],
        },
    )

    for i, result in enumerate(results, start=1):
        print(f"[Chain step {i}: {result.template_name}]")
        print(f"Rendered prompt:\n{result.rendered_prompt}")
        print(f"Simulated output: {result.output}")
        print(f"State keys after this step: {list(result.state_snapshot.keys())}\n")

    _section("Demonstration complete")


if __name__ == "__main__":
    main()
