from __future__ import annotations

import argparse
import json
import shlex
import sys
from importlib.metadata import metadata
from pathlib import Path
from typing import Any

from . import __version__
from .errors import McCallError
from .personas import broad_panel
from .results import load_results, normalize, summarize
from .store import Store, digest, now, slug


def emit(value: dict[str, Any]) -> int:
    print(json.dumps(value, indent=2, sort_keys=True))
    return 0 if value.get("ok", True) else 1


def read_object(path: Path) -> dict[str, Any]:
    value = Store.read(path)
    if not isinstance(value, dict):
        raise McCallError("invalid_input", f"Expected a JSON object in {path}.")
    return value


def cmd_guide(args: argparse.Namespace) -> dict[str, Any]:
    return {"ok": True, "command": "guide", "markdown": metadata("mccall")["Description"]}


def cmd_next(args: argparse.Namespace) -> dict[str, Any]:
    try:
        store = Store.open()
    except McCallError as exc:
        if exc.code != "project_not_found":
            raise
        return {"ok": True, "command": "next", "next_command": "mccall init PATH"}
    if not role_path(store).is_file():
        recommendation = "mccall role import ROLE.json"
    elif not store.records("posts"):
        recommendation = "mccall post add POST.md --label LABEL"
    elif not store.records("panels"):
        recommendation = "mccall panel preset broad"
    else:
        studies = store.records("studies")
        if not studies:
            recommendation = shlex.join(["mccall", "study", "build", "--panel", store.records("panels")[0]["id"]])
        else:
            for study in studies:
                sid = study["id"]
                if not (store.base / "results" / f"{sid}.json").exists():
                    return {"ok": True, "command": "next", "study": sid, "jobs_path": study["jobs_path"],
                            "next_command": shlex.join(["mccall", "results", "ingest", "RESULTS.ep", "--study", sid]),
                            "reason": "Run the saved job through ep and supply the resulting Results file."}
                if not (store.base / "reports" / f"{sid}.md").exists():
                    recommendation = shlex.join(["mccall", "report", "build", "--study", sid])
                    break
            else:
                return {"ok": True, "command": "next", "complete": True, "reports_dir": str(store.base / "reports")}
    return {"ok": True, "command": "next", "next_command": recommendation}


def cmd_init(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.path).resolve()
    Store(root).initialize(args.name or root.name)
    return {"ok": True, "command": "init", "project": str(root)}


def cmd_role_import(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    role = read_object(Path(args.path))
    role.setdefault("id", slug(str(role.get("title", "role"))))
    role["updated_at"] = now()
    Store.write(store.base / "role" / "role.json", role)
    return {"ok": True, "command": "role.import", "role_id": role["id"]}


def role_path(store: Store) -> Path:
    return store.base / "role" / "role.json"


def cmd_role_set(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    path = role_path(store)
    role = Store.read(path) if path.exists() else {}
    updates = {
        key: value for key, value in {
            "title": args.title,
            "mission": args.mission,
            "compensation": args.compensation,
            "location": args.location,
            "success_after_six_months": args.success_after_six_months,
        }.items() if value is not None
    }
    if not role and "title" not in updates:
        raise McCallError("invalid_input", "A new role requires `--title`.")
    role.update(updates)
    role["id"] = slug(str(role["title"]))
    role["updated_at"] = now()
    Store.write(path, role)
    return {"ok": True, "command": "role.set", "role_id": role["id"], "updated": sorted(updates)}


def cmd_role_add_responsibility(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    path = role_path(store)
    role = Store.read(path)
    values = role.setdefault("responsibilities", [])
    if args.text not in values:
        values.append(args.text)
    role["updated_at"] = now()
    Store.write(path, role)
    return {"ok": True, "command": "role.responsibility.add", "role_id": role["id"], "count": len(values)}


def cmd_role_add_qualification(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    path = role_path(store)
    role = Store.read(path)
    field = f"{args.kind}_qualifications"
    values = role.setdefault(field, [])
    if args.text not in values:
        values.append(args.text)
    role["updated_at"] = now()
    Store.write(path, role)
    return {
        "ok": True,
        "command": "role.qualification.add",
        "role_id": role["id"],
        "kind": args.kind,
        "count": len(values),
    }


def cmd_role_show(args: argparse.Namespace) -> dict[str, Any]:
    role = Store.read(role_path(Store.open()))
    return {"ok": True, "command": "role.show", "role": role}


def cmd_bulk_import(args: argparse.Namespace) -> dict[str, Any]:
    """Import a role, posts, personas, and panels from one JSON manifest."""
    store = Store.open()
    manifest_path = Path(args.path).resolve()
    manifest = read_object(manifest_path)
    base = manifest_path.parent
    role = manifest.get("role")
    posts = manifest.get("posts", [])
    panels = manifest.get("panels", [])
    if not isinstance(role, dict):
        raise McCallError("invalid_input", "Bulk manifest requires a `role` object.")
    if not isinstance(posts, list) or not posts:
        raise McCallError("invalid_input", "Bulk manifest requires a non-empty `posts` list.")
    if not isinstance(panels, list) or not panels:
        raise McCallError("invalid_input", "Bulk manifest requires a non-empty `panels` list.")

    role = dict(role)
    role.setdefault("id", slug(str(role.get("title", "role"))))
    role["updated_at"] = now()
    prepared_posts = []
    for item in posts:
        if not isinstance(item, dict) or not item.get("id") or not item.get("path"):
            raise McCallError("invalid_input", "Every bulk post requires `id` and `path`.")
        source = (base / str(item["path"])).resolve()
        text = source.read_text()
        identifier = slug(str(item["id"]))
        prepared_posts.append({
            "id": identifier,
            "label": item.get("label") or identifier,
            "text": text,
            "source_path": str(source),
            "sha256": digest(text),
            "created_at": now(),
        })

    prepared_personas: dict[str, dict[str, Any]] = {}
    prepared_panels = []
    for panel in panels:
        if not isinstance(panel, dict) or not panel.get("id") or not isinstance(panel.get("personas"), list):
            raise McCallError("invalid_input", "Every bulk panel requires `id` and a `personas` list.")
        persona_ids = []
        for persona in panel["personas"]:
            if not isinstance(persona, dict):
                raise McCallError("invalid_input", "Bulk personas must be JSON objects.")
            for field in ("name", "traits", "source_type"):
                if field not in persona:
                    raise McCallError("invalid_input", f"Bulk persona is missing required field `{field}`.")
            identifier = slug(str(persona.get("id") or persona["name"]))
            persona_ids.append(identifier)
            prepared_personas[identifier] = {**persona, "id": identifier, "created_at": now()}
        prepared_panels.append({
            "id": slug(str(panel["id"])),
            "label": panel.get("label") or panel["id"],
            "persona_ids": persona_ids,
            "source_type": panel.get("source_type") or "mixed",
            "created_at": now(),
        })

    targets = [store.base / "posts" / f"{item['id']}.json" for item in prepared_posts]
    targets += [store.base / "personas" / f"{identifier}.json" for identifier in prepared_personas]
    targets += [store.base / "panels" / f"{item['id']}.json" for item in prepared_panels]
    collisions = [str(path) for path in targets if path.exists()]
    if collisions:
        raise McCallError("already_exists", f"Bulk import would overwrite existing artifacts: {collisions}")

    Store.write(store.base / "role" / "role.json", role)
    for item in prepared_posts:
        Store.write(store.base / "posts" / f"{item['id']}.json", item)
    for identifier, item in prepared_personas.items():
        Store.write(store.base / "personas" / f"{identifier}.json", item)
    for item in prepared_panels:
        Store.write(store.base / "panels" / f"{item['id']}.json", item)
    return {
        "ok": True,
        "command": "import",
        "role_id": role["id"],
        "posts": len(prepared_posts),
        "personas": len(prepared_personas),
        "panels": len(prepared_panels),
    }


def cmd_post_add(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    source = Path(args.path)
    text = source.read_text()
    identifier = slug(args.id or args.label or source.stem)
    record = {
        "id": identifier,
        "label": args.label or identifier,
        "text": text,
        "source_path": str(source.resolve()),
        "sha256": digest(text),
        "created_at": now(),
    }
    path = store.add_record("posts", identifier, record)
    return {"ok": True, "command": "post.add", "post_id": identifier, "path": str(path)}


def cmd_post_list(args: argparse.Namespace) -> dict[str, Any]:
    records = Store.open().records("posts")
    return {"ok": True, "command": "post.list", "posts": [
        {key: value.get(key) for key in ("id", "label", "sha256", "created_at")} for value in records
    ]}


def cmd_panel_preset(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    if args.preset != "broad":
        raise McCallError("invalid_input", f"Unknown panel preset: {args.preset}")
    personas = broad_panel()
    for persona in personas:
        path = store.base / "personas" / f"{persona['id']}.json"
        if not path.exists():
            Store.write(path, {**persona, "created_at": now()})
    panel_id = slug(args.id or args.preset)
    panel = {
        "id": panel_id,
        "label": args.label or f"{args.preset.title()} synthetic panel",
        "persona_ids": [item["id"] for item in personas],
        "source_type": "synthetic",
        "created_at": now(),
    }
    store.add_record("panels", panel_id, panel)
    return {"ok": True, "command": "panel.preset", "panel_id": panel_id, "personas": len(personas)}


def cmd_panel_add_persona(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    value = read_object(Path(args.path))
    for field in ("name", "traits", "source_type"):
        if field not in value:
            raise McCallError("invalid_input", f"Persona is missing required field `{field}`.")
    identifier = slug(str(value.get("id") or value["name"]))
    value.update({"id": identifier, "created_at": now()})
    store.add_record("personas", identifier, value)
    panel = store.record("panels", args.panel)
    if identifier not in panel["persona_ids"]:
        panel["persona_ids"].append(identifier)
        Store.write(store.base / "panels" / f"{args.panel}.json", panel)
    return {"ok": True, "command": "panel.add-persona", "panel_id": args.panel, "persona_id": identifier}


def cmd_panel_list(args: argparse.Namespace) -> dict[str, Any]:
    return {"ok": True, "command": "panel.list", "panels": Store.open().records("panels")}


def cmd_study_build(args: argparse.Namespace) -> dict[str, Any]:
    from .edsl_bridge import build_jobs, save_jobs

    store = Store.open()
    role = store.read(store.base / "role" / "role.json")
    post_ids = args.post or [item["id"] for item in store.records("posts")]
    if len(post_ids) < 1:
        raise McCallError("invalid_input", "A study requires at least one job post.")
    posts = [store.record("posts", item) for item in post_ids]
    panel = store.record("panels", args.panel)
    personas = [store.record("personas", item) for item in panel["persona_ids"]]
    study_id = slug(args.id or f"{'-vs-'.join(post_ids)}-{args.panel}")
    jobs = build_jobs(role, posts, personas)
    artifact_path = Path(args.output).resolve() if args.output else Path.cwd() / f"{study_id}.jobs.ep"
    if artifact_path.suffix != ".ep":
        raise McCallError("invalid_input", "Study output must use the `.ep` extension.")
    artifact = save_jobs(jobs, artifact_path)
    study = {
        "id": study_id,
        "role_id": role["id"],
        "post_ids": post_ids,
        "panel_id": panel["id"],
        "persona_ids": panel["persona_ids"],
        "expected_results": len(posts) * len(personas),
        "jobs_path": artifact["path"],
        "jobs_commit": artifact.get("commit"),
        "created_at": now(),
    }
    store.add_record("studies", study_id, study)
    return {"ok": True, "command": "study.build", "study": study}


def cmd_results_ingest(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    study = store.record("studies", args.study)
    rows = normalize(load_results(Path(args.path)), args.study)
    expected_pairs = {(post, persona) for post in study["post_ids"] for persona in study["persona_ids"]}
    actual_pairs = {(row["post_id"], row["persona_id"]) for row in rows}
    unknown = actual_pairs - expected_pairs
    if unknown:
        raise McCallError("results_mismatch", f"Results contain unexpected post/persona pairs: {sorted(unknown)}")
    output = store.base / "results" / f"{args.study}.json"
    Store.write(output, {"study_id": args.study, "rows": rows, "summary": summarize(rows), "ingested_at": now()})
    return {
        "ok": True,
        "command": "results.ingest",
        "study_id": args.study,
        "responses": len(rows),
        "complete": actual_pairs == expected_pairs,
        "path": str(output),
    }


def cmd_report_build(args: argparse.Namespace) -> dict[str, Any]:
    store = Store.open()
    result = store.read(store.base / "results" / f"{args.study}.json")
    summary = result["summary"]
    lines = [f"# McCall study: {args.study}", "", "Synthetic responses are diagnostic evidence, not observed applicant behavior.", ""]
    for post in sorted(summary["posts"], key=lambda item: summary["ranking"].index(item["post_id"])):
        rate = post["positive_application_rate"]
        lines.extend([
            f"## {post['post_label']} (`{post['post_id']}`)", "",
            f"- Responses: {post['responses']}",
            f"- Positive application rate: {rate:.0%}" if rate is not None else "- Positive application rate: unavailable",
            f"- Decisions: {json.dumps(post['application_decisions'], sort_keys=True)}", "",
            "### Revision suggestions", "",
            *[f"- {item}" for item in post["revision_suggestions"]], "",
        ])
    output = store.base / "reports" / f"{args.study}.md"
    output.write_text("\n".join(lines).rstrip() + "\n")
    return {"ok": True, "command": "report.build", "study_id": args.study, "path": str(output)}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="mccall", description="Test job posts with auditable AI simulations.")
    root.add_argument("--version", action="version", version=__version__)
    commands = root.add_subparsers(dest="group", required=True)
    commands.add_parser("guide", help="Read the package workflow.").set_defaults(handler=cmd_guide)
    commands.add_parser("next", help="Suggest a step for this study.").set_defaults(handler=cmd_next)
    init = commands.add_parser("init")
    init.add_argument("path")
    init.add_argument("--name")
    init.set_defaults(handler=cmd_init)

    bulk_import = commands.add_parser("import", help="Bulk-import a role, posts, personas, and panels.")
    bulk_import.add_argument("path")
    bulk_import.set_defaults(handler=cmd_bulk_import)

    role = commands.add_parser("role").add_subparsers(dest="command", required=True)
    role_set = role.add_parser("set")
    role_set.add_argument("--title")
    role_set.add_argument("--mission")
    role_set.add_argument("--compensation")
    role_set.add_argument("--location")
    role_set.add_argument("--success-after-six-months")
    role_set.set_defaults(handler=cmd_role_set)
    role_import = role.add_parser("import")
    role_import.add_argument("path")
    role_import.set_defaults(handler=cmd_role_import)
    responsibility = role.add_parser("responsibility").add_subparsers(dest="role_command", required=True)
    responsibility_add = responsibility.add_parser("add")
    responsibility_add.add_argument("text")
    responsibility_add.set_defaults(handler=cmd_role_add_responsibility)
    qualification = role.add_parser("qualification").add_subparsers(dest="role_command", required=True)
    qualification_add = qualification.add_parser("add")
    qualification_add.add_argument("text")
    qualification_add.add_argument("--kind", choices=["required", "preferred"], required=True)
    qualification_add.set_defaults(handler=cmd_role_add_qualification)
    role_show = role.add_parser("show")
    role_show.set_defaults(handler=cmd_role_show)

    post = commands.add_parser("post").add_subparsers(dest="command", required=True)
    post_add = post.add_parser("add")
    post_add.add_argument("path")
    post_add.add_argument("--id")
    post_add.add_argument("--label")
    post_add.set_defaults(handler=cmd_post_add)
    post_list = post.add_parser("list")
    post_list.set_defaults(handler=cmd_post_list)

    panel = commands.add_parser("panel").add_subparsers(dest="command", required=True)
    preset = panel.add_parser("preset")
    preset.add_argument("preset", choices=["broad"])
    preset.add_argument("--id")
    preset.add_argument("--label")
    preset.set_defaults(handler=cmd_panel_preset)
    add_persona = panel.add_parser("add-persona")
    add_persona.add_argument("path")
    add_persona.add_argument("--panel", required=True)
    add_persona.set_defaults(handler=cmd_panel_add_persona)
    panel_list = panel.add_parser("list")
    panel_list.set_defaults(handler=cmd_panel_list)

    study = commands.add_parser("study").add_subparsers(dest="command", required=True)
    build = study.add_parser("build")
    build.add_argument("--post", action="append", help="Post ID; repeat to compare multiple posts. Defaults to all.")
    build.add_argument("--panel", required=True)
    build.add_argument("--id")
    build.add_argument("--output", help="Jobs package path; defaults to STUDY_ID.jobs.ep in the current directory.")
    build.set_defaults(handler=cmd_study_build)

    results = commands.add_parser("results").add_subparsers(dest="command", required=True)
    ingest = results.add_parser("ingest")
    ingest.add_argument("path")
    ingest.add_argument("--study", required=True)
    ingest.set_defaults(handler=cmd_results_ingest)

    report = commands.add_parser("report").add_subparsers(dest="command", required=True)
    report_build = report.add_parser("build")
    report_build.add_argument("--study", required=True)
    report_build.set_defaults(handler=cmd_report_build)
    return root


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        return emit(args.handler(args))
    except McCallError as exc:
        return emit({"ok": False, "errors": [exc.to_dict()]})
    except (OSError, ValueError) as exc:
        return emit({"ok": False, "errors": [{"code": "io_error", "message": str(exc)}]})


if __name__ == "__main__":
    sys.exit(main())
