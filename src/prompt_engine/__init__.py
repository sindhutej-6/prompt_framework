"""
prompt_engine
=============

A reusable Python framework for managing and rendering LLM prompts,
built on top of Pydantic (validation) and Jinja2 (templating).

Typical usage::

    from prompt_engine import TemplateLoader, RenderEngine, PromptChain

    loader = TemplateLoader("templates/")
    templates = loader.load_all()

    engine = RenderEngine()
    prompt = engine.render(templates["zero_shot_summary"], text="...")
"""

from .schema import PromptTemplate
from .loader import TemplateLoader
from .engine import RenderEngine
from .chaining import PromptChain, ChainStepResult
from .exceptions import (
    PromptEngineError,
    MissingVariableError,
    TemplateLoadError,
    TemplateNotFoundError,
)

__all__ = [
    "PromptTemplate",
    "TemplateLoader",
    "RenderEngine",
    "PromptChain",
    "ChainStepResult",
    "PromptEngineError",
    "MissingVariableError",
    "TemplateLoadError",
    "TemplateNotFoundError",
]

__version__ = "0.1.0"
