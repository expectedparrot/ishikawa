"""Agent-friendly commands. Successful mutations always validate the full project."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import click
from pydantic import ValidationError

from . import __version__
from .analysis import next_actions, summarize
from .example import example
from .models import Analysis, TEMPLATES
from .render import render_html, render_markdown, render_svg
from .store import Store, write_text


@click.group()
@click.option(
    "--project-dir",
    type=click.Path(path_type=Path),
    default=Path("."),
    envvar="ISHIKAWA_PROJECT_DIR",
    help="Project root (contains .ishikawa/).",
)
@click.option("--human", is_flag=True, help="Print readable output instead of a JSON envelope.")
@click.version_option(__version__)
@click.pass_context
def app(ctx, project_dir, human):
    """Analyze possible causes and render fishbone diagrams. No network access required."""
    ctx.ensure_object(dict)
    ctx.obj.update(store=Store(project_dir), human=human)


def emit(data, project=None, *, warnings=None, steps=None):
    ctx = click.get_current_context()
    if hasattr(data, "model_dump"):
        data = data.model_dump()
    payload = {
        "schema_version": "1.0",
        "ok": True,
        "command": ctx.command_path.split()[1:],
        "data": data,
        "warnings": warnings or [],
        "next_actions": steps if steps is not None else next_actions(project) if project else [],
    }
    if ctx.obj["human"]:
        click.echo(json.dumps(data, indent=2, ensure_ascii=False))
        if payload["next_actions"]:
            click.echo("Next: " + "; ".join(payload["next_actions"]))
    else:
        click.echo(json.dumps(payload, ensure_ascii=False))


def store() -> Store:
    return click.get_current_context().obj["store"]


def mutate(method, *args, **kwargs):
    with store().transaction() as current:
        project = current.load()
        result = getattr(project, method)(*args, **kwargs)
        current.save(project)
    emit(result, project)


@app.command()
@click.option("--title", required=True)
@click.option(
    "--effect", required=True, help="Specific observed problem, with scope and measurement."
)
@click.option("--template", type=click.Choice(list(TEMPLATES)), default="6m", show_default=True)
@click.option("--context", default="")
def init(title, effect, template, context):
    """Initialize a project without replacing existing analysis."""
    project = Analysis.new(title, effect, template, context)
    with store().transaction() as current:
        if current.path.exists():
            raise ValueError("Project already exists; use project import --replace to replace it.")
        current.save(project)
    emit(project, project)


@app.command("example")
def example_command():
    """Create a fictional late-dispatch analysis in a new project."""
    project = example()
    with store().transaction() as current:
        if current.path.exists():
            raise ValueError("Project already exists; choose a new --project-dir for the example.")
        current.save(project)
    emit(project, project, steps=["diagram --output fishbone.svg", "report --output report.html"])


@app.group("project")
def project_group():
    """Inspect, export, or import the complete project."""


@project_group.command("show")
def show():
    project = store().load()
    emit(project, project)


@project_group.command("update")
@click.option("--title")
@click.option("--effect")
@click.option("--context")
def project_update(**changes):
    with store().transaction() as current:
        data = current.load().model_dump()
        data.update({k: v for k, v in changes.items() if v is not None})
        project = Analysis.model_validate(data)
        current.save(project)
    emit(project, project)


def export_artifact(output: Path, content: str, force: bool):
    if output.resolve() == store().path.resolve():
        raise ValueError("Artifact output cannot overwrite the project's source file")
    write_text(output, content, overwrite=force)


@project_group.command("export")
@click.option("--output", required=True, type=click.Path(path_type=Path))
@click.option("--force", is_flag=True)
def project_export(output, force):
    project = store().load()
    export_artifact(output, project.model_dump_json(indent=2) + "\n", force)
    emit({"path": str(output)}, project)


@project_group.command("import")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--replace", is_flag=True, help="Replace an existing project after validating the import."
)
def project_import(source, replace):
    project = Analysis.model_validate_json(source.read_text(encoding="utf-8"))
    with store().transaction() as current:
        if current.path.exists() and not replace:
            raise ValueError("Project already exists; pass --replace to import over it")
        current.save(project)
    emit(project, project)


@app.group()
def category():
    """Manage the main fishbone branches."""


@category.command("add")
@click.option("--name", required=True)
def category_add(name):
    mutate("add_category", name)


@category.command("list")
def category_list():
    project = store().load()
    emit([c.model_dump() for c in project.categories], project)


@app.group()
def cause():
    """Record causes, why chains, and explicit assessments."""


@cause.command("add")
@click.option("--category", "category_id", required=True)
@click.option("--label", required=True)
@click.option("--parent", "parent_id", help="Parent cause ID for a deeper why.")
@click.option(
    "--mechanism", default="", help="How this cause could produce its parent or the effect."
)
@click.option(
    "--priority", type=click.IntRange(1, 5), help="Investigation priority: 1 low, 5 high."
)
def cause_add(category_id, label, **values):
    mutate("add_cause", category_id, label, **values)


@cause.command("update")
@click.argument("cause_id")
@click.option("--label")
@click.option("--mechanism")
@click.option("--status", type=click.Choice(["hypothesis", "supported", "refuted", "inconclusive"]))
@click.option("--rationale")
@click.option("--priority", type=click.IntRange(1, 5))
def cause_update(cause_id, **changes):
    mutate("update", "causes", cause_id, **{k: v for k, v in changes.items() if v is not None})


@cause.command("list")
def cause_list():
    project = store().load()
    emit([c.model_dump() for c in project.causes], project)


@app.group()
def evidence():
    """Attach observations and traceable sources to causes."""


@evidence.command("add")
@click.option("--cause", "cause_id", required=True)
@click.option("--observation", required=True)
@click.option("--source", required=True)
@click.option(
    "--relation", type=click.Choice(["supports", "contradicts", "context"]), default="context"
)
def evidence_add(cause_id, observation, source, relation):
    mutate("add_evidence", cause_id, observation, source, relation=relation)


@app.group()
def action():
    """Track investigations and corrective actions."""


@action.command("add")
@click.option("--cause", "cause_id", required=True)
@click.option("--description", required=True)
@click.option("--kind", type=click.Choice(["investigation", "corrective"]), default="investigation")
@click.option("--owner", default="")
@click.option("--success-criterion", default="")
def action_add(cause_id, description, **values):
    mutate("add_action", cause_id, description, **values)


@action.command("update")
@click.argument("action_id")
@click.option("--description")
@click.option("--owner")
@click.option("--success-criterion")
@click.option("--status", type=click.Choice(["planned", "in_progress", "done"]))
@click.option("--outcome")
def action_update(action_id, **changes):
    mutate("update", "actions", action_id, **{k: v for k, v in changes.items() if v is not None})


@app.command()
def status():
    """Summarize the current analysis and investigation gaps."""
    project = store().load()
    emit(summarize(project), project)


@app.command()
def analyze():
    """List evidence gaps, conflicting observations, and prioritized investigations."""
    project = store().load()
    emit(
        summarize(project),
        project,
        warnings=[
            "Priorities are user-assigned, not probabilities. Leaf causes are not proven root causes."
        ],
    )


@app.command()
def validate():
    """Validate schema, references, acyclic hierarchy, and assessment requirements."""
    project = store().load()
    emit({"valid": True}, project)


@app.command("next")
def next_command():
    """Suggest the next steps from the current project state."""
    project = store().load()
    emit({"steps": next_actions(project)}, project)


@app.command("agent-start")
def agent_start():
    """Explain the method and resume a project if present."""
    project = store().load() if store().path.exists() else None
    emit(
        {
            "method": [
                "Define one specific observed effect and scope.",
                "Choose categories; record concrete causal mechanisms.",
                "Ask why to add subcauses without assuming five levels are necessary.",
                "Attach supporting and contradicting observations with sources.",
                "Set investigation priorities and test hypotheses.",
                "Record assessments, actions, outcomes, and render the report.",
            ],
            "guidance": "Preserve uncertainty. Generated ideas are hypotheses, not observed evidence. "
            "Ask the user for domain facts when needed; use project show to inspect the full record.",
            "project_found": project is not None,
        },
        project,
        steps=None
        if project
        else ["init --title 'Analysis title' --effect 'Specific observed problem'"],
    )


@app.command()
def schema():
    """Print the JSON Schema for portable project files."""
    emit(Analysis.model_json_schema())


@app.command()
@click.option("--output", required=True, type=click.Path(path_type=Path))
@click.option("--force", is_flag=True)
def diagram(output, force):
    """Render a standalone SVG fishbone (no Graphviz dependency)."""
    if output.suffix.lower() != ".svg":
        raise ValueError("Diagram output must end in .svg")
    project = store().load()
    export_artifact(output, render_svg(project), force)
    emit({"path": str(output), "format": "svg"}, project)


@app.command()
@click.option("--output", required=True, type=click.Path(path_type=Path))
@click.option("--force", is_flag=True)
def report(output, force):
    """Render a self-contained HTML or Markdown report, inferred from its extension."""
    renderer = {".html": render_html, ".md": render_markdown}.get(output.suffix.lower())
    if renderer is None:
        raise ValueError("Report output must end in .html or .md")
    project = store().load()
    export_artifact(output, renderer(project), force)
    emit({"path": str(output), "format": output.suffix[1:]}, project)


app.add_command(agent_start, name="guide")


def main():
    try:
        app(standalone_mode=False, prog_name="ishikawa")
    except (click.ClickException, ValueError, OSError) as exc:
        if isinstance(exc, ValidationError):
            message = "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'project'}: {e['msg']}"
                for e in exc.errors(include_input=False)
            )
        else:
            message = exc.format_message() if isinstance(exc, click.ClickException) else str(exc)
        click.echo(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "ok": False,
                    "command": sys.argv[1:],
                    "error": {
                        "code": "CLI_USAGE"
                        if isinstance(exc, click.ClickException)
                        else "VALIDATION_OR_IO",
                        "message": message,
                    },
                    "warnings": [],
                    "next_actions": [],
                }
            )
        )
        raise SystemExit(2 if isinstance(exc, click.ClickException) else 1) from None
    except click.Abort:
        raise SystemExit(130) from None
