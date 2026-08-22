import pytest

from prompt_engine.chaining import PromptChain
from prompt_engine.engine import RenderEngine
from prompt_engine.exceptions import MissingVariableError
from prompt_engine.schema import PromptTemplate


@pytest.fixture
def engine():
    return RenderEngine()


def test_render_substitutes_variables(engine):
    tmpl = PromptTemplate(
        name="greet",
        description="Greets a user.",
        input_variables=["user_name"],
        template="Hello, {{ user_name }}!",
    )
    result = engine.render(tmpl, user_name="Alice")
    assert result == "Hello, Alice!"


def test_render_raises_on_missing_variable(engine):
    tmpl = PromptTemplate(
        name="UserBio",
        description="Bio template.",
        input_variables=["user_name", "user_age"],
        template="{{ user_name }} is {{ user_age }} years old.",
    )
    with pytest.raises(MissingVariableError) as exc_info:
        engine.render(tmpl, user_name="Alice")

    assert "UserBio" in str(exc_info.value)
    assert "user_age" in str(exc_info.value)
    assert exc_info.value.missing_variables == ["user_age"]


def test_few_shot_loop_renders(engine):
    tmpl = PromptTemplate(
        name="fewshot",
        description="Few-shot example.",
        input_variables=["examples", "target_text"],
        template=(
            "{% for e in examples %}{{ e.text }} -> {{ e.sentiment }}\n{% endfor %}"
            "{{ target_text }} ->"
        ),
    )
    result = engine.render(
        tmpl,
        examples=[{"text": "great", "sentiment": "Positive"}],
        target_text="ok",
    )
    assert "great -> Positive" in result
    assert result.strip().endswith("ok ->")


def test_prompt_chain_threads_state(engine):
    step1 = PromptTemplate(
        name="step1",
        description="First step.",
        input_variables=["topic"],
        template="Write about {{ topic }}.",
    )
    step2 = PromptTemplate(
        name="step2",
        description="Second step, depends on step1's output.",
        input_variables=["step_1_output"],
        template="Critique this: {{ step_1_output }}",
    )

    chain = PromptChain(engine)
    results = chain.execute_chain([step1, step2], initial_inputs={"topic": "cats"})

    assert len(results) == 2
    assert results[0].output_key == "step_1_output"
    assert results[0].output in results[1].rendered_prompt
