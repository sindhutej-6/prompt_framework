from pathlib import Path

from prompt_engine.loader import TemplateLoader


def test_loader_loads_valid_yaml_and_json(tmp_path: Path):
    (tmp_path / "a.yaml").write_text(
        "name: a\ndescription: A template.\ninput_variables: [x]\ntemplate: 'Hi {{ x }}'\n"
    )
    (tmp_path / "b.json").write_text(
        '{"name": "b", "description": "B template.", "input_variables": [], "template": "static"}'
    )

    loader = TemplateLoader(tmp_path)
    templates = loader.load_all()

    assert set(templates.keys()) == {"a", "b"}
    assert templates["a"].input_variables == ["x"]


def test_loader_skips_invalid_file_by_default(tmp_path: Path):
    (tmp_path / "good.yaml").write_text(
        "name: good\ndescription: ok\ninput_variables: []\ntemplate: 'ok'\n"
    )
    (tmp_path / "bad.yaml").write_text("description: missing name and template\n")

    loader = TemplateLoader(tmp_path)
    templates = loader.load_all()

    assert "good" in templates
    assert len(templates) == 1


def test_loader_strict_mode_raises(tmp_path: Path):
    (tmp_path / "bad.json").write_text('{"description": "missing fields"}')

    loader = TemplateLoader(tmp_path)
    import pytest
    from prompt_engine.exceptions import TemplateLoadError

    with pytest.raises(TemplateLoadError):
        loader.load_all(strict=True)
