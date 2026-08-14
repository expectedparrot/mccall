from __future__ import annotations

from typing import Any


def broad_panel() -> list[dict[str, Any]]:
    common = {"source_type": "synthetic", "source_note": "McCall broad-panel preset; not observed applicant data"}
    return [
        {**common, "id": "conventional-fit", "name": "Conventional strong fit", "traits": {
            "career_situation": "Currently employed in the same occupation",
            "fit": "Meets all required qualifications and most preferred qualifications",
            "decision_style": "Selective; needs a clear improvement over the current role",
        }},
        {**common, "id": "nontraditional-fit", "name": "Nontraditional strong fit", "traits": {
            "career_situation": "Built relevant skills through an adjacent occupation and independent work",
            "fit": "Can perform the work but lacks one conventional credential",
            "decision_style": "Looks closely for evidence that equivalent experience is accepted",
        }},
        {**common, "id": "career-changer", "name": "Career changer", "traits": {
            "career_situation": "Moving from an adjacent field",
            "fit": "Has transferable skills but limited title-matched experience",
            "decision_style": "Needs responsibilities and trainable requirements to be explicit",
        }},
        {**common, "id": "passive-candidate", "name": "Passive candidate", "traits": {
            "career_situation": "Employed and not actively searching",
            "fit": "Likely qualified",
            "decision_style": "Applies only when compensation, scope, and flexibility are compelling and credible",
        }},
        {**common, "id": "near-fit", "name": "Near fit", "traits": {
            "career_situation": "Active job seeker in the occupation",
            "fit": "Meets required qualifications but misses one preferred qualification",
            "decision_style": "May self-select out when preferred and required criteria are blurred",
        }},
        {**common, "id": "risk-sensitive", "name": "Risk-sensitive candidate", "traits": {
            "career_situation": "Considering a move but prioritizes stability and manageable workload",
            "fit": "Qualified",
            "decision_style": "Scrutinizes vague culture language, workload signals, and missing process details",
        }},
    ]
