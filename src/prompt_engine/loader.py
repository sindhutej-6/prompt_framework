"""
Template loading logic for prompt_engine.

Responsible for walking a directory of YAML/JSON template definitions,
parsing each file's raw contents, and validating them against the
PromptTemplate Pydantic schema. Bad files are logged and skipped rather
than crashing the whole load — a single malformed template should never
take down an application at startup.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Iterable, Union

import yaml
from pydantic import ValidationError

from .exceptions import TemplateLoadError, TemplateNotFoundError
from .schema import PromptTemplate

logger = logging.getLogger("prompt_engine.loader")

_YAML_SUFFIXES = {".yaml", ".yml"}
_JSON_SUFFIXES = {".json"}


class TemplateLoader:
    """Loads and validates :class:`PromptTemplate` objects from a directory.

    Args:
        directory: Path to a folder containing ``.yaml``, ``.yml``, or
            ``.json`` template definition files.
    """

    def __init__(self, directory: Union[str, Path]):
        self.directory = Path(directory)
        self._registry: Dict[str, PromptTemplate] = {}

    def load_all(self, strict: bool = False) -> Dict[str, PromptTemplate]:
        """Load every template file in ``self.directory``.

        Args:
            strict: If True, the first invalid file raises a
                :class:`TemplateLoadError` immediately. If False (default),
                invalid files are logged as warnings and skipped so that
                one bad file cannot crash the entire application.

        Returns:
            A dict mapping ``template.name`` -> :class:`PromptTemplate`.
        """
        if not self.directory.exists():
            raise TemplateLoadError(str(self.directory), "directory does not exist.")
        if not self.directory.is_dir():
            raise TemplateLoadError(str(self.directory), "path is not a directory.")

        registry: Dict[str, PromptTemplate] = {}

        for file_path in self._iter_template_files():
            try:
                data = self._parse_file(file_path)
                template = PromptTemplate.model_validate(data)
            except (yaml.YAMLError, json.JSONDecodeError) as exc:
                reason = f"could not parse file as {file_path.suffix}: {exc}"
                if strict:
                    raise TemplateLoadError(str(file_path), reason) from exc
                logger.warning("Skipping '%s': %s", file_path, reason)
                continue
            except ValidationError as exc:
                reason = f"schema validation failed: {exc}"
                if strict:
                    raise TemplateLoadError(str(file_path), reason) from exc
                logger.warning("Skipping '%s': %s", file_path, reason)
                continue
            except OSError as exc:
                reason = f"could not read file: {exc}"
                if strict:
                    raise TemplateLoadError(str(file_path), reason) from exc
                logger.warning("Skipping '%s': %s", file_path, reason)
                continue

            if template.name in registry:
                logger.warning(
                    "Duplicate template name '%s' found in '%s' — overwriting previous entry.",
                    template.name,
                    file_path,
                )
            registry[template.name] = template

        self._registry = registry
        return registry

    def get(self, name: str) -> PromptTemplate:
        """Retrieve a single template by name from the last completed load."""
        try:
            return self._registry[name]
        except KeyError as exc:
            raise TemplateNotFoundError(name) from exc

    @property
    def registry(self) -> Dict[str, PromptTemplate]:
        """The dict of templates produced by the most recent call to load_all()."""
        return self._registry

    def _iter_template_files(self) -> Iterable[Path]:
        suffixes = _YAML_SUFFIXES | _JSON_SUFFIXES
        for path in sorted(self.directory.iterdir()):
            if path.is_file() and path.suffix.lower() in suffixes:
                yield path

    @staticmethod
    def _parse_file(file_path: Path) -> dict:
        raw_text = file_path.read_text(encoding="utf-8")
        if file_path.suffix.lower() in _YAML_SUFFIXES:
            return yaml.safe_load(raw_text) or {}
        return json.loads(raw_text)
