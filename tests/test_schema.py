import pytest
from pydantic import ValidationError

from prompt_engine.schema import PromptTemplate


def test_valid_template_parses():
    tmpl = PromptTemplate(
        name="greet",
        description="Greets a user.",
        input_variables=["user_name"],
        template="Hello, {{ user_name }}!",
    )
    assert tmpl.name == "greet"
    assert tmpl.input_variables == ["user_name"]


def test_missing_required_field_raises():
    with pytest.raises(ValidationError):
        PromptTemplate(
            description="Missing name and template.",
            input_variables=[],
        )


def test_defaults_for_optional_fields():
    tmpl = PromptTemplate(
        name="x",
        description="d",
        input_variables=[],
        template="static text",
    )
    assert tmpl.pattern is None
    assert tmpl.tags == []
