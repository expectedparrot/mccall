from __future__ import annotations

from mccall.results import summarize


def test_summary_compares_posts() -> None:
    rows = [
        {"post_id": "a", "post_label": "A", "answers": {
            "application_decision": "probably_apply", "post_clarity": "clear",
            "missing_information": ["salary"], "revision_suggestion": "Add salary",
        }},
        {"post_id": "a", "post_label": "A", "answers": {
            "application_decision": "unsure", "post_clarity": "mixed",
            "missing_information": [], "revision_suggestion": "Clarify scope",
        }},
        {"post_id": "b", "post_label": "B", "answers": {
            "application_decision": "definitely_apply", "post_clarity": "very_clear",
            "missing_information": [], "revision_suggestion": "Shorten intro",
        }},
    ]
    result = summarize(rows)
    assert result["ranking"] == ["b", "a"]
    by_id = {post["post_id"]: post for post in result["posts"]}
    assert by_id["a"]["positive_application_rate"] == 0.5
    assert by_id["b"]["positive_application_rate"] == 1.0
