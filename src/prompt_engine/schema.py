"""
Pydantic schema definitions for prompt_engine.

The PromptTemplate model is the single source of truth for what a valid
template file looks like on disk. Any YAML/JSON file that does not conform
to this shape will fail validation the moment it's loaded, rather than
failing mysteriously later at render time.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class PromptTemplate(BaseModel):
    """A single, strictly-typed prompt template definition.

    Attributes:
        name: A unique identifier for the template (used as its registry key).
        description: A human-readable explanation of what the prompt does.
        input_variables: The definitive list of variable names that MUST be
            supplied at render time. Used for pre-flight validation before
            handing control to Jinja2.
        template: The raw prompt string, written using Jinja2 syntax
            (e.g. ``{{ variable }}``, ``{% for x in items %}``).
        pattern: Optional metadata tag describing the prompting technique
            this template demonstrates (e.g. "zero-shot", "few-shot",
            "chain-of-thought", "role-based", "structured-output"). Not
            required by the core engine, but useful for organizing and
            filtering the template library.
        tags: Optional freeform labels for additional categorization.
    """

    name: str = Field(..., min_length=1, description="Unique identifier for the template.")
    description: str = Field(..., min_length=1, description="Human-readable explanation of the prompt's purpose.")
    input_variables: List[str] = Field(
        default_factory=list,
        description="All variable names that must be provided at render time.",
    )
    template: str = Field(..., min_length=1, description="The Jinja2 prompt template string.")

    pattern: Optional[str] = Field(
        default=None,
        description="The prompt engineering pattern this template demonstrates.",
    )
    tags: List[str] = Field(default_factory=list, description="Optional freeform labels.")

    @field_validator("input_variables")
    @classmethod
    def _no_blank_variable_names(cls, value: List[str]) -> List[str]:
        for item in value:
            if not isinstance(item, str) or not item.strip():
                raise ValueError("input_variables entries must be non-empty strings.")
        return value

    @field_validator("name")
    @classmethod
    def _no_whitespace_only_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name must not be blank.")
        return value

    model_config = {
        "extra": "ignore",  # Unknown keys in a template file are tolerated, not fatal.
        "str_strip_whitespace": False,
    }
