import json
from pathlib import Path
import subprocess
import sys

from ishikawa import Analysis
from ishikawa.store import Store


ROOT = Path(__file__).resolve().parents[1]


def run(root, *args, ok=True):
    result = subprocess.run(
        [sys.executable, "-m", "ishikawa", "--project-dir", str(root), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["ok"] == ok, result.stdout + result.stderr
    assert (result.returncode == 0) == ok
    return payload


def test_full_workflow(tmp_path):
    assert not run(tmp_path, "agent-start")["data"]["project_found"]
    run(tmp_path, "init", "--title", "Late orders", "--effect", "18% late")
    assert run(tmp_path, "status")["command"] == ["status"]
    run(tmp_path, "cause", "add", "--category", "cat-3", "--label", "Late batch", "--priority", "5")
    run(
        tmp_path,
        "cause",
        "add",
        "--category",
        "cat-3",
        "--label",
        "Old schedule",
        "--parent",
        "cause-1",
    )
    run(
        tmp_path,
        "evidence",
        "add",
        "--cause",
        "cause-1",
        "--observation",
        "Batch missed pickup",
        "--source",
        "Dispatch log",
        "--relation",
        "supports",
    )
    run(
        tmp_path,
        "cause",
        "update",
        "cause-1",
        "--status",
        "supported",
        "--rationale",
        "Timing explains delay",
    )
    run(tmp_path, "action", "add", "--cause", "cause-1", "--description", "Earlier batch")
    run(
        tmp_path,
        "action",
        "update",
        "action-1",
        "--status",
        "done",
        "--outcome",
        "Late rate declined",
    )
    assert run(tmp_path, "validate")["data"]["valid"]
    assert run(tmp_path, "analyze")["data"]["without_evidence"] == ["cause-2"]
    for command, name in [
        ("diagram", "fishbone.svg"),
        ("report", "report.html"),
        ("report", "report.md"),
    ]:
        output = tmp_path / name
        run(tmp_path, command, "--output", str(output))
        assert output.stat().st_size > 100
        run(tmp_path, command, "--output", str(output), ok=False)
        run(tmp_path, command, "--output", str(output), "--force")
    source = tmp_path / "export.json"
    run(tmp_path, "project", "export", "--output", str(source))
    other = tmp_path / "other"
    run(other, "project", "import", str(source))
    assert Store(other).load() == Store(tmp_path).load()


def test_errors_do_not_change_project(tmp_path):
    run(tmp_path, "example")
    path = Store(tmp_path).path
    original = path.read_bytes()
    run(tmp_path, "init", "--title", "Oops", "--effect", "Oops", ok=False)
    run(tmp_path, "cause", "add", "--category", "missing", "--label", "Invalid", ok=False)
    run(tmp_path, "cause", "update", "cause-1", "--status", "supported", ok=False)
    run(
        tmp_path,
        "cause",
        "add",
        "--category",
        "cat-1",
        "--label",
        "Oops",
        "--priority",
        "7",
        ok=False,
    )
    assert path.read_bytes() == original
    run(tmp_path, "project", "export", "--output", str(path), "--force", ok=False)
    source = tmp_path / "bad.json"
    source.write_text('{"title":"broken"}')
    run(tmp_path, "project", "import", str(source), "--replace", ok=False)
    assert path.read_bytes() == original


def test_lock_and_failed_transaction(tmp_path):
    current = Store(tmp_path)
    with current.transaction():
        current.save(Analysis.new("Title", "Effect"))
        error = run(tmp_path, "category", "add", "--name", "Extra", ok=False)
        assert "locked" in error["error"]["message"]
    run(tmp_path, "category", "add", "--name", "Extra")
    assert not (current.path.parent / "write.lock").exists()


def test_usage_and_missing_project(tmp_path):
    assert run(tmp_path, "nonsense", ok=False)["error"]["code"] == "CLI_USAGE"
    run(tmp_path, "status", ok=False)
    run(tmp_path, "init", "--title", "Missing effect", ok=False)


def test_custom_categories_and_schema(tmp_path):
    run(tmp_path, "init", "--title", "Title", "--effect", "Effect", "--template", "custom")
    assert run(tmp_path, "next")["data"]["steps"][0].startswith("category add")
    run(tmp_path, "category", "add", "--name", "Systems")
    assert len(run(tmp_path, "category", "list")["data"]) == 1
    assert "properties" in run(tmp_path, "schema")["data"]
