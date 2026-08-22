"""
Custom exception hierarchy for the prompt_engine framework.

Using domain-specific exceptions (rather than letting raw KeyError,
jinja2.UndefinedError, or yaml.YAMLError bubble up) gives library
consumers a stable, predictable contract to catch against.
"""

from __future__ import annotations


class PromptEngineError(Exception):
    """Base class for all exceptions raised by prompt_engine."""


class TemplateLoadError(PromptEngineError):
    """Raised when a template file cannot be parsed or fails schema validation.

    This is raised internally per-file during a *strict* load, and is also
    used to wrap the underlying parsing/validation error so callers get a
    consistent exception type regardless of whether the root cause was a
    YAML syntax error, a JSON syntax error, or a Pydantic ValidationError.
    """

    def __init__(self, file_path: str, reason: str):
        self.file_path = file_path
        self.reason = reason
        super().__init__(f"Failed to load template from '{file_path}': {reason}")


class TemplateNotFoundError(PromptEngineError):
    """Raised when a requested template name does not exist in the registry."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(f"No template registered under the name '{name}'.")


class MissingVariableError(PromptEngineError):
    """Raised when a template is rendered without all of its required variables.

    Carries structured metadata (`template_name`, `missing_variables`) in
    addition to a human-readable message, so calling code can programmatically
    react (e.g. prompt a user for the missing fields) rather than parsing
    the string.
    """

    def __init__(self, template_name: str, missing_variables: list[str]):
        self.template_name = template_name
        self.missing_variables = missing_variables

        if len(missing_variables) == 1:
            detail = f"variable '{missing_variables[0]}' which was not provided"
        else:
            joined = ", ".join(f"'{v}'" for v in missing_variables)
            detail = f"variables [{joined}] which were not provided"

        message = f"Template '{template_name}' requires {detail}."
        super().__init__(message)
