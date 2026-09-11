from xml.etree import ElementTree as ET

from ishikawa import Analysis, render_html, render_markdown, render_svg
from ishikawa.example import example


def test_svg_contains_every_cause_and_is_deterministic():
    project = example()
    svg = render_svg(project)
    assert svg == render_svg(project)
    root = ET.fromstring(svg)
    content = " ".join(root.itertext())
    for cause in project.causes:
        assert cause.label in content
    assert "OBSERVED EFFECT" in content
    assert len(root.findall(".//{http://www.w3.org/2000/svg}path")) >= len(project.causes)


def test_user_content_cannot_inject_html_or_svg():
    hostile = '<script>alert("hello")</script> & other text'
    project = Analysis.new(hostile, hostile, context=hostile)
    cause = project.add_cause("cat-1", hostile, mechanism=hostile)
    project.add_evidence(cause.id, hostile, hostile)
    project.add_action(cause.id, hostile, owner=hostile, success_criterion=hostile)
    svg = render_svg(project)
    ET.fromstring(svg)
    assert "<script>" not in svg
    html = render_html(project)
    assert html.count("<script>") == 1  # only the report's fixed filter script
    assert "&lt;script&gt;" in html
    assert "<script>" not in render_markdown(project)


def test_empty_and_long_diagrams():
    project = Analysis.new("Long title " * 50, "Long effect " * 100, template="custom")
    ET.fromstring(render_svg(project))
    category = project.add_category("Unusual category " * 10)
    parent = None
    for _ in range(30):
        cause = project.add_cause(category.id, "Lengthy cause " * 15, parent_id=parent)
        parent = cause.id
    svg = render_svg(project)
    root = ET.fromstring(svg)
    width, height = float(root.attrib["width"]), float(root.attrib["height"])
    for node in root.findall(".//{http://www.w3.org/2000/svg}text"):
        assert 0 <= float(node.attrib["x"]) < width
        assert 0 <= float(node.attrib["y"]) < height
    assert "cause-30" in svg


def test_reports_preserve_observations_and_action_outcomes():
    project = example()
    project.update("actions", "action-1", status="done", outcome="Late dispatches fell to 4%")
    for text in [render_html(project), render_markdown(project)]:
        assert "Late dispatches fell to 4%" in text
        assert "Fictional maintenance log" in text
        assert "contradicts" in text
        assert "Warehouse lead" in text
