"""Validated, portable project schema and mutation helpers."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]
Status = Literal["hypothesis", "supported", "refuted", "inconclusive"]
Relation = Literal["supports", "contradicts", "context"]

TEMPLATES = {
    "6m": ["People", "Machines", "Methods", "Materials", "Measurement", "Environment"],
    "4s": ["Surroundings", "Suppliers", "Systems", "Skills"],
    "8p": [
        "Product",
        "Price",
        "Place",
        "Promotion",
        "People",
        "Process",
        "Physical evidence",
        "Performance",
    ],
    "custom": [],
}


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Category(Record):
    id: Identifier
    name: Text


class Cause(Record):
    id: Identifier
    category_id: Identifier
    label: Text
    parent_id: Identifier | None = None
    mechanism: str = ""
    status: Status = "hypothesis"
    rationale: str = ""
    priority: Annotated[int, Field(strict=True, ge=1, le=5)] | None = None


class Evidence(Record):
    id: Identifier
    cause_id: Identifier
    observation: Text
    source: Text
    relation: Relation = "context"


class Action(Record):
    id: Identifier
    cause_id: Identifier
    description: Text
    kind: Literal["investigation", "corrective"] = "investigation"
    owner: str = ""
    success_criterion: str = ""
    status: Literal["planned", "in_progress", "done"] = "planned"
    outcome: str = ""


class Analysis(Record):
    schema_version: Literal["1.0"] = "1.0"
    title: Text
    effect: Text
    context: str = ""
    categories: list[Category] = Field(default_factory=list)
    causes: list[Cause] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_graph(self) -> Analysis:
        records = [*self.categories, *self.causes, *self.evidence, *self.actions]
        ids = [r.id for r in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Record IDs must be unique")
        names = [c.name.casefold() for c in self.categories]
        if len(names) != len(set(names)):
            raise ValueError("Category names must be unique")
        categories = {c.id for c in self.categories}
        causes = {c.id: c for c in self.causes}
        for cause in self.causes:
            if cause.category_id not in categories:
                raise ValueError(f"Unknown category: {cause.category_id}")
            visited = {cause.id}
            node = cause
            while node.parent_id is not None:
                if node.parent_id not in causes:
                    raise ValueError(f"Unknown parent: {node.parent_id}")
                if node.parent_id in visited:
                    raise ValueError("Cause hierarchy contains a cycle")
                visited.add(node.parent_id)
                node = causes[node.parent_id]
                if node.category_id != cause.category_id:
                    raise ValueError("Parent and child must belong to the same category")
            if cause.status in {"supported", "refuted"}:
                relation = "supports" if cause.status == "supported" else "contradicts"
                if not cause.rationale.strip() or not any(
                    e.cause_id == cause.id and e.relation == relation for e in self.evidence
                ):
                    raise ValueError(
                        f"{cause.id}: {cause.status} needs rationale and {relation} evidence"
                    )
        for record in [*self.evidence, *self.actions]:
            if record.cause_id not in causes:
                raise ValueError(f"Unknown cause: {record.cause_id}")
        for action in self.actions:
            if action.status == "done" and not action.outcome.strip():
                raise ValueError(f"Completed action {action.id} needs an outcome")
        return self

    @classmethod
    def new(cls, title: str, effect: str, template: str = "6m", context: str = "") -> Analysis:
        if template not in TEMPLATES:
            raise ValueError(f"Unknown template: {template}")
        return cls(
            title=title,
            effect=effect,
            context=context,
            categories=[
                Category(id=f"cat-{i}", name=name) for i, name in enumerate(TEMPLATES[template], 1)
            ],
        )

    def _append(self, field: str, prefix: str, model: type[Record], **values):
        data = self.model_dump()
        used = {
            r["id"] for key in ("categories", "causes", "evidence", "actions") for r in data[key]
        }
        index = 1
        while f"{prefix}-{index}" in used:
            index += 1
        record = model(id=f"{prefix}-{index}", **values)
        data[field].append(record.model_dump())
        validated = Analysis.model_validate(data)
        setattr(self, field, getattr(validated, field))
        return record

    def add_category(self, name: str) -> Category:
        return self._append("categories", "cat", Category, name=name)

    def add_cause(self, category_id: str, label: str, **values) -> Cause:
        return self._append(
            "causes", "cause", Cause, category_id=category_id, label=label, **values
        )

    def add_evidence(self, cause_id: str, observation: str, source: str, **values) -> Evidence:
        return self._append(
            "evidence",
            "ev",
            Evidence,
            cause_id=cause_id,
            observation=observation,
            source=source,
            **values,
        )

    def add_action(self, cause_id: str, description: str, **values) -> Action:
        return self._append(
            "actions", "action", Action, cause_id=cause_id, description=description, **values
        )

    def update(self, field: Literal["causes", "actions"], record_id: str, **changes) -> Record:
        if field not in {"causes", "actions"}:
            raise ValueError("Only causes and actions can be updated with this method")
        if "id" in changes:
            raise ValueError("Record IDs cannot be changed")
        data = self.model_dump()
        for index, record in enumerate(data[field]):
            if record["id"] == record_id:
                record.update(changes)
                validated = Analysis.model_validate(data)
                setattr(self, field, getattr(validated, field))
                return getattr(self, field)[index]
        raise ValueError(f"Unknown record: {record_id}")

    def descendants(self, category_id: str) -> list[tuple[Cause, int]]:
        """Stable preorder, without recursion limits for long why chains."""
        children: dict[str | None, list[Cause]] = {}
        for cause in self.causes:
            if cause.category_id == category_id:
                children.setdefault(cause.parent_id, []).append(cause)
        stack = [(c, 0) for c in reversed(children.get(None, []))]
        result = []
        while stack:
            cause, depth = stack.pop()
            result.append((cause, depth))
            stack.extend((c, depth + 1) for c in reversed(children.get(cause.id, [])))
        return result
