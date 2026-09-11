"""Descriptive analysis and explicit investigation gaps, never causal scores."""

from collections import Counter

from .models import Analysis


def summarize(project: Analysis) -> dict:
    evidence = {c.id: [e for e in project.evidence if e.cause_id == c.id] for c in project.causes}
    parent_ids = {c.parent_id for c in project.causes}
    ranked = sorted(project.causes, key=lambda c: (-(c.priority or 0), c.id))
    return {
        "title": project.title,
        "effect": project.effect,
        "counts": {
            "categories": len(project.categories),
            "causes": len(project.causes),
            "evidence": len(project.evidence),
            "actions": len(project.actions),
        },
        "statuses": dict(Counter(c.status for c in project.causes)),
        "empty_categories": [
            c.id
            for c in project.categories
            if not any(n.category_id == c.id for n in project.causes)
        ],
        "without_evidence": [c.id for c in project.causes if not evidence[c.id]],
        "conflicting_evidence": [
            c.id
            for c in project.causes
            if {"supports", "contradicts"} <= {e.relation for e in evidence[c.id]}
        ],
        "leaf_causes": [c.id for c in project.causes if c.id not in parent_ids],
        "investigation_queue": [
            {
                "id": c.id,
                "label": c.label,
                "priority": c.priority,
                "has_open_investigation": any(
                    a.cause_id == c.id and a.kind == "investigation" and a.status != "done"
                    for a in project.actions
                ),
            }
            for c in ranked
            if c.status in {"hypothesis", "inconclusive"}
        ],
        "open_actions": [a.id for a in project.actions if a.status != "done"],
    }


def next_actions(project: Analysis) -> list[str]:
    if not project.categories:
        return ["category add --name 'A relevant category'"]
    if not project.causes:
        return [f"cause add --category {project.categories[0].id} --label 'A possible cause'"]
    summary = summarize(project)
    if summary["without_evidence"]:
        return [
            f"evidence add --cause {summary['without_evidence'][0]} "
            "--observation 'What was observed' --source 'Traceable source' --relation context"
        ]
    if summary["investigation_queue"]:
        cause = summary["investigation_queue"][0]["id"]
        return [
            f"action add --cause {cause} --description 'Test this causal mechanism'",
            f"cause update {cause} --status inconclusive --rationale 'Current assessment'",
        ]
    if summary["open_actions"]:
        return [
            f"action update {summary['open_actions'][0]} --status done --outcome 'Observed result'"
        ]
    return ["report --output report.html"]
