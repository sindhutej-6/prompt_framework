"""
Sequential prompt chaining for prompt_engine.

Real LLM workflows frequently need multiple prompts executed in sequence,
where the (simulated, in this library) output of one step becomes an input
variable available to the next. PromptChain implements that state-passing
mechanism on top of RenderEngine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .engine import RenderEngine
from .schema import PromptTemplate


@dataclass
class ChainStepResult:
    """The outcome of a single step in a prompt chain.

    Attributes:
        template_name: Name of the template rendered at this step.
        rendered_prompt: The fully rendered prompt string sent for this step.
        output: The (simulated) model output produced for this step, which
            gets merged into state for subsequent steps.
        output_key: The state dictionary key under which ``output`` was stored.
        state_snapshot: A copy of the full state dict *after* this step ran.
    """

    template_name: str
    rendered_prompt: str
    output: str
    output_key: str
    state_snapshot: Dict[str, Any] = field(default_factory=dict)


class PromptChain:
    """Executes an ordered sequence of PromptTemplates, threading state between them.

    Args:
        engine: A RenderEngine instance used to render each step.
        simulate_fn: Optional callable ``(rendered_prompt: str) -> str`` used
            to produce a step's "model output". This library never calls a
            real LLM API — by default, the simulated output is simply the
            rendered prompt string itself (echoed back), which is sufficient
            to prove that state flows correctly from step to step. Pass your
            own function here to plug in different simulated behavior (or,
            in a real application, an actual API call).
    """

    def __init__(
        self,
        engine: RenderEngine,
        simulate_fn: Optional[Callable[[str], str]] = None,
    ) -> None:
        self.engine = engine
        self.simulate_fn = simulate_fn or self._default_simulate

    def execute_chain(
        self,
        templates: List[PromptTemplate],
        initial_inputs: Dict[str, Any],
    ) -> List[ChainStepResult]:
        """Render and "execute" each template in sequence.

        Args:
            templates: An ordered list of PromptTemplate instances to run.
            initial_inputs: The starting variable state available to the
                first template.

        Returns:
            A list of ChainStepResult objects, one per step, in order.
        """
        state: Dict[str, Any] = dict(initial_inputs)
        results: List[ChainStepResult] = []

        for index, template in enumerate(templates, start=1):
            rendered_prompt = self.engine.render(template, **state)
            output = self.simulate_fn(rendered_prompt)

            output_key = f"step_{index}_output"
            state[output_key] = output

            results.append(
                ChainStepResult(
                    template_name=template.name,
                    rendered_prompt=rendered_prompt,
                    output=output,
                    output_key=output_key,
                    state_snapshot=dict(state),
                )
            )

        return results

    @staticmethod
    def _default_simulate(rendered_prompt: str) -> str:
        """Default stand-in for an LLM call: echoes a summary of the prompt.

        This library intentionally never makes real network calls to an
        LLM provider. This default simply proves the plumbing works by
        returning a short, deterministic derivative of the rendered prompt.
        """
        snippet = rendered_prompt.strip().replace("\n", " ")
        if len(snippet) > 80:
            snippet = snippet[:77] + "..."
        return f"[simulated output based on prompt: \"{snippet}\"]"
