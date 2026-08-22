"""
Rendering logic for prompt_engine, built on top of Jinja2.

The RenderEngine's job is narrow and deliberate: given a validated
PromptTemplate and a set of runtime keyword arguments, perform a strict
pre-flight check against `template.input_variables`, then hand off to
Jinja2 for the actual string substitution.
"""

from __future__ import annotations

from typing import Any, Dict

from jinja2 import Environment, StrictUndefined, TemplateSyntaxError

from .exceptions import MissingVariableError, PromptEngineError
from .schema import PromptTemplate


class RenderEngine:
    """Renders :class:`PromptTemplate` instances into final prompt strings."""

    def __init__(self) -> None:
        # StrictUndefined ensures Jinja raises loudly on any variable
        # referenced in the template string but absent from the render
        # context, rather than silently rendering an empty string. In
        # practice our own pre-flight check (below) catches this first
        # and raises a friendlier MissingVariableError, but StrictUndefined
        # remains a safety net for variables used in the template body
        # that were never declared in input_variables.
        self.env = Environment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)

    def render(self, template: PromptTemplate, **kwargs: Any) -> str:
        """Render a template with the given runtime variables.

        Args:
            template: A validated PromptTemplate instance.
            **kwargs: Runtime variables referenced by the template string.

        Returns:
            The fully rendered prompt string.

        Raises:
            MissingVariableError: If any of ``template.input_variables`` is
                not present in ``kwargs``.
            PromptEngineError: If the template string contains invalid
                Jinja2 syntax, or another rendering error occurs.
        """
        self._validate_inputs(template, kwargs)

        try:
            compiled = self.env.from_string(template.template)
            return compiled.render(**kwargs)
        except TemplateSyntaxError as exc:
            raise PromptEngineError(
                f"Template '{template.name}' contains invalid Jinja2 syntax: {exc}"
            ) from exc

    @staticmethod
    def _validate_inputs(template: PromptTemplate, provided: Dict[str, Any]) -> None:
        """Pre-flight check: every declared input_variable must be provided."""
        missing = [var for var in template.input_variables if var not in provided]
        if missing:
            raise MissingVariableError(template_name=template.name, missing_variables=missing)
