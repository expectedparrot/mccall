from __future__ import annotations

import json
from pathlib import Path

from mccall.cli import main


def output(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def test_multi_post_project_workflow(tmp_path: Path, monkeypatch, capsys) -> None:
    project = tmp_path / "project"
    assert main(["init", str(project), "--name", "Hiring test"]) == 0
    assert output(capsys)["ok"]
    monkeypatch.chdir(project)

    role = tmp_path / "role.json"
    role.write_text(json.dumps({"title": "Backend Engineer", "required_qualifications": ["Python"]}))
    assert main(["role", "import", str(role)]) == 0
    assert output(capsys)["role_id"] == "backend-engineer"

    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("# Backend Engineer\nFive years required.")
    second.write_text("# Backend Engineer\nEquivalent experience welcomed.")
    assert main(["post", "add", str(first), "--id", "current", "--label", "Current"]) == 0
    output(capsys)
    assert main(["post", "add", str(second), "--id", "alternative", "--label", "Alternative"]) == 0
    output(capsys)
    assert main(["panel", "preset", "broad"]) == 0
    panel = output(capsys)
    assert panel["personas"] == 6

    assert main(["post", "list"]) == 0
    posts = output(capsys)["posts"]
    assert [item["id"] for item in posts] == ["alternative", "current"]
    assert (project / ".mccall" / "personas" / "nontraditional-fit.json").exists()


def test_persona_requires_provenance(tmp_path: Path, monkeypatch, capsys) -> None:
    project = tmp_path / "project"
    main(["init", str(project)])
    output(capsys)
    monkeypatch.chdir(project)
    main(["panel", "preset", "broad"])
    output(capsys)
    persona = tmp_path / "persona.json"
    persona.write_text(json.dumps({"name": "Candidate", "traits": {}}))
    assert main(["panel", "add-persona", str(persona), "--panel", "broad"]) == 1
    error = output(capsys)["errors"][0]
    assert error["code"] == "invalid_input"
    assert "source_type" in error["message"]


def test_bulk_import(tmp_path: Path, monkeypatch, capsys) -> None:
    project = tmp_path / "project"
    main(["init", str(project)])
    output(capsys)
    monkeypatch.chdir(project)
    (project / "original.md").write_text("Economist needed.")
    (project / "revised.md").write_text("Applied economist needed. Salary disclosed.")
    manifest = {
        "role": {"title": "Applied Economist"},
        "posts": [
            {"id": "original", "path": "original.md"},
            {"id": "revised", "path": "revised.md"},
        ],
        "panels": [{
            "id": "economists",
            "personas": [{
                "id": "policy-researcher",
                "name": "Policy researcher",
                "source_type": "manual",
                "traits": {"fit": "adjacent credential"},
            }],
        }],
    }
    path = project / "study-inputs.json"
    path.write_text(json.dumps(manifest))
    assert main(["import", str(path)]) == 0
    result = output(capsys)
    assert result["posts"] == 2
    assert result["personas"] == 1
    assert (project / ".mccall" / "panels" / "economists.json").exists()


def test_role_can_be_built_incrementally(tmp_path: Path, monkeypatch, capsys) -> None:
    project = tmp_path / "project"
    main(["init", str(project)])
    output(capsys)
    monkeypatch.chdir(project)
    assert main(["role", "set", "--title", "Applied Economist", "--mission", "Improve decisions"]) == 0
    assert output(capsys)["role_id"] == "applied-economist"
    assert main(["role", "responsibility", "add", "Design experiments"]) == 0
    assert output(capsys)["count"] == 1
    assert main([
        "role", "qualification", "add", "Causal inference", "--kind", "required"
    ]) == 0
    assert output(capsys)["kind"] == "required"
    assert main(["role", "show"]) == 0
    role = output(capsys)["role"]
    assert role["responsibilities"] == ["Design experiments"]
    assert role["required_qualifications"] == ["Causal inference"]


def test_study_output_option_is_public() -> None:
    from mccall.cli import parser

    args = parser().parse_args([
        "study", "build", "--panel", "broad", "--post", "original",
        "--id", "diagnostic", "--output", "jobs/diagnostic.jobs.ep",
    ])
    assert args.output == "jobs/diagnostic.jobs.ep"


def test_next_follows_saved_role_and_posts(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    def recommendation():
        assert main(["next"]) == 0
        return output(capsys)["next_command"]

    assert recommendation() == "mccall init PATH"
    assert main(["init", "."]) == 0
    output(capsys)
    assert recommendation() == "mccall role import ROLE.json"
    assert main(["role", "set", "--title", "Engineer"]) == 0
    output(capsys)
    assert recommendation().startswith("mccall post add")
