import pytest
from pydantic import ValidationError

from ishikawa import Analysis
from ishikawa.analysis import summarize
from ishikawa.example import example


def test_round_trip_and_investigation_semantics():
    project = example()
    assert Analysis.model_validate_json(project.model_dump_json()) == project
    summary = summarize(project)
    assert summary["conflicting_evidence"] == ["cause-2"]
    assert summary["investigation_queue"][0]["id"] == "cause-7"
    assert "cause-3" not in summary["leaf_causes"]
    assert project.descendants("cat-3")[1][1] == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["causes"][0].update(category_id="missing"),
        lambda d: d["causes"][0].update(parent_id="missing"),
        lambda d: d["causes"][0].update(parent_id="cause-1"),
        lambda d: d["causes"][0].update(parent_id="cause-2"),
        lambda d: d["evidence"][0].update(cause_id="missing"),
        lambda d: d["actions"][0].update(cause_id="missing"),
        lambda d: d["categories"][0].update(id="cause-1"),
        lambda d: d["categories"][0].update(name="Machines"),
        lambda d: d.update(schema_version="2.0"),
        lambda d: d.update(surprise=True),
        lambda d: d["causes"][0].update(priority=True),
        lambda d: d["causes"][0].update(priority=6),
    ],
)
def test_rejects_invalid_graphs(change):
    data = example().model_dump()
    change(data)
    with pytest.raises(ValidationError):
        Analysis.model_validate(data)


def test_deep_cycle():
    project = Analysis.new("Title", "Effect")
    parent = project.add_cause("cat-1", "First")
    child = project.add_cause("cat-1", "Second", parent_id=parent.id)
    before = project.model_dump_json()
    with pytest.raises(ValidationError, match="cycle"):
        project.update("causes", parent.id, parent_id=child.id)
    assert project.model_dump_json() == before


def test_assessments_require_matching_evidence_and_rationale():
    project = Analysis.new("Title", "Effect")
    cause = project.add_cause("cat-1", "Cause")
    before = project.model_dump_json()
    with pytest.raises(ValidationError):
        project.update("causes", cause.id, status="supported", rationale="Belief alone")
    assert project.model_dump_json() == before
    project.add_evidence(cause.id, "Observed", "Source", relation="supports")
    with pytest.raises(ValidationError):
        project.update("causes", cause.id, status="supported")
    project.update("causes", cause.id, status="supported", rationale="Explains the mechanism")
    with pytest.raises(ValidationError):
        project.update("causes", cause.id, status="refuted", rationale="Opposite conclusion")
    project.add_evidence(cause.id, "Counterexample", "Another source", relation="contradicts")
    project.update("causes", cause.id, status="refuted", rationale="Counterexample rules it out")


def test_action_completion_needs_outcome():
    project = example()
    with pytest.raises(ValidationError, match="outcome"):
        project.update("actions", "action-1", status="done")
    project.update("actions", "action-1", status="done", outcome="No measurable improvement")
    assert project.causes[2].status == "supported"


def test_invalid_add_leaves_state_unchanged():
    project = example()
    before = project.model_dump_json()
    with pytest.raises(ValidationError):
        project.add_cause("missing", "Orphan")
    assert project.model_dump_json() == before
