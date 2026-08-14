"""EDSL construction boundary. This module builds portable jobs but never runs them."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .errors import McCallError


def _imports() -> tuple[Any, ...]:
    try:
        from edsl import Agent, AgentList, Jobs, Scenario, ScenarioList, Survey
        from edsl.questions import QuestionFreeText, QuestionList, QuestionMultipleChoice
    except ImportError as exc:
        raise McCallError(
            "missing_dependency",
            "EDSL is required to build study artifacts.",
            hint="Install McCall with `pip install -e '.[edsl]'`.",
        ) from exc
    return Agent, AgentList, Jobs, Scenario, ScenarioList, Survey, QuestionFreeText, QuestionList, QuestionMultipleChoice


def build_jobs(role: dict[str, Any], posts: list[dict[str, Any]], personas: list[dict[str, Any]]) -> Any:
    Agent, AgentList, Jobs, Scenario, ScenarioList, Survey, QFree, QList, QMultiple = _imports()
    context = "{{ candidate_instructions }}\n\n"
    questions = [
        QMultiple(
            question_name="application_decision",
            question_text=(
                context + "Read the job post as this candidate. Based only on information in the post, would you apply?"
            ),
            question_options=["definitely_apply", "probably_apply", "unsure", "probably_not", "definitely_not"],
        ),
        QFree(
            question_name="decision_reason",
            question_text=context + "Explain the primary reason for your application decision in 2-4 sentences.",
        ),
        QList(
            question_name="decisive_passages",
            question_text=context + "Quote up to three short passages from the post that most affected your decision.",
            max_list_items=3,
        ),
        QList(
            question_name="missing_information",
            question_text=context + "List up to five pieces of missing information that matter to your decision.",
            max_list_items=5,
        ),
        QMultiple(
            question_name="perceived_fit",
            question_text=context + "How well do you believe your background fits this post?",
            question_options=["very_high", "high", "mixed", "low", "very_low"],
        ),
        QFree(
            question_name="role_summary",
            question_text=context + "In your own words, describe what this employee would do and how success would be judged.",
        ),
        QMultiple(
            question_name="post_clarity",
            question_text=context + "How clear is the post about responsibilities, qualifications, and working conditions?",
            question_options=["very_clear", "clear", "mixed", "unclear", "very_unclear"],
        ),
        QFree(
            question_name="revision_suggestion",
            question_text=context + "What single change would most improve this post for a candidate like you?",
        ),
    ]
    agents = AgentList([
        Agent(name=persona["name"], traits={**persona["traits"], "persona_id": persona["id"]})
        for persona in personas
    ])
    scenarios = ScenarioList([
        Scenario({
            "post_id": post["id"],
            "post_label": post["label"],
            "job_post": post["text"],
            "candidate_instructions": (
                "The job post appears below. Do not assume facts from outside it.\n\n{{ job_post }}"
            ),
        }) for post in posts
    ])
    survey = Survey(questions)
    return Jobs(survey=survey).by(agents).by(scenarios)


def save_jobs(jobs: Any, path: Path) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise McCallError("already_exists", f"EDSL artifact already exists: {path}")
    info = jobs.git.save(path, message="Build McCall multi-post study")
    return {"path": str(info.get("path", path)), "commit": info.get("commit")}
