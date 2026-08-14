from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .errors import McCallError

POSITIVE = {"definitely_apply", "probably_apply"}


def load_results(path: Path) -> Any:
    try:
        from edsl import Results
    except ImportError as exc:
        raise McCallError("missing_dependency", "EDSL is required to ingest .ep Results.") from exc
    try:
        return Results.git.load(path) if path.suffix == ".ep" else Results.from_dict(json.loads(path.read_text()))
    except Exception as exc:
        raise McCallError("invalid_results", f"Could not load Results from {path}: {exc}") from exc


def normalize(results: Any, study_id: str) -> list[dict[str, Any]]:
    rows = []
    for index, result in enumerate(results):
        value = result.to_dict(add_edsl_version=False)
        scenario = value.get("scenario", {})
        agent = value.get("agent", {})
        rows.append({
            "response_id": f"{study_id}-response-{index + 1}",
            "study_id": study_id,
            "post_id": scenario.get("post_id"),
            "post_label": scenario.get("post_label"),
            "persona_id": agent.get("traits", {}).get("persona_id"),
            "persona_name": agent.get("name"),
            "answers": value.get("answer", {}),
        })
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["post_id"])].append(row)
    posts = []
    for post_id, values in sorted(grouped.items()):
        decisions = Counter(row["answers"].get("application_decision") for row in values)
        clarity = Counter(row["answers"].get("post_clarity") for row in values)
        positive = sum(count for answer, count in decisions.items() if answer in POSITIVE)
        posts.append({
            "post_id": post_id,
            "post_label": values[0].get("post_label"),
            "responses": len(values),
            "positive_application_rate": positive / len(values) if values else None,
            "application_decisions": dict(decisions),
            "clarity": dict(clarity),
            "missing_information": [
                item for row in values for item in (row["answers"].get("missing_information") or [])
            ],
            "revision_suggestions": [
                row["answers"].get("revision_suggestion") for row in values
                if row["answers"].get("revision_suggestion")
            ],
        })
    ranking = sorted(
        posts,
        key=lambda item: (item["positive_application_rate"] is not None, item["positive_application_rate"] or 0),
        reverse=True,
    )
    return {"posts": posts, "ranking": [item["post_id"] for item in ranking]}
