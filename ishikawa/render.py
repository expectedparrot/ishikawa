"""Dependency-free SVG fishbones and portable reports."""

from html import escape
import textwrap

from .analysis import summarize
from .models import Analysis

COLORS = {
    "hypothesis": "#64748b",
    "supported": "#087f6e",
    "refuted": "#be4152",
    "inconclusive": "#a66b08",
}
NOTE = (
    "Causes are hypotheses to investigate. Status reflects the recorded assessment; "
    "a diagram, a leaf cause, or an investigation priority does not establish causation."
)


def _wrap(value: str, width: int = 38) -> list[str]:
    return textwrap.wrap(value, width=width, break_long_words=True) or [""]


def _text(x, y, lines, *, size=13, color="#253449", weight="400"):
    spans = "".join(
        f'<tspan x="{x}" dy="{0 if i == 0 else 18}">{escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
        f'font-weight="{weight}">{spans}</text>'
    )


def render_svg(project: Analysis, *, linked: bool = False) -> str:
    """Draw all causes; canvas expands for long labels, categories, and why chains."""
    project = Analysis.model_validate(project.model_dump())
    groups = [project.descendants(c.id) for c in project.categories]
    depth = max((d for group in groups for _, d in group), default=0)
    column = 440 + depth * 48
    pair_count = max(1, (len(groups) + 1) // 2)
    header = max((len(_wrap(c.name, 36)) * 18 for c in project.categories), default=18)
    row_sizes = [
        [len(_wrap(f"{c.id}: {c.label}", 38)) * 18 + 24 for c, _ in group] for group in groups
    ]
    extent = max(180, max((sum(rows) for rows in row_sizes), default=0) + header + 70)
    width = 60 + pair_count * column + 300
    title_lines = _wrap(project.title, min(90, (width - 64) // 14))
    top = 60 + 22 * len(title_lines)
    spine = top + extent
    height = spine + extent + 105
    end = 40 + pair_count * column
    output = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(project.title)} — fishbone diagram</title>',
        f'<desc id="desc">{escape(project.effect)}. {escape(NOTE)}</desc>',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        '<g font-family="system-ui, sans-serif">',
        _text(32, 35, title_lines, size=23, weight="700"),
        f'<path d="M32 {spine} H{end + 10}" stroke="#20344d" stroke-width="4"/>',
        f'<path d="M{end} {spine - 7} l12 7 -12 7" fill="#20344d"/>',
    ]
    effect_lines = _wrap(project.effect, 27)
    box_height = max(92, len(effect_lines) * 18 + 48)
    # The effect can be longer than either half of the fishbone.
    if box_height > 2 * extent:
        extra = box_height - 2 * extent
        height += extra
        output[0] = (
            output[0]
            .replace(f'height="{height - extra}"', f'height="{height}"')
            .replace(f'viewBox="0 0 {width} {height - extra}"', f'viewBox="0 0 {width} {height}"')
        )
    box_top = max(top, spine - box_height / 2)
    output += [
        f'<rect x="{end + 18}" y="{box_top}" width="260" height="{box_height}" '
        'rx="12" fill="#20344d"/>',
        _text(end + 34, box_top + 25, ["OBSERVED EFFECT"], size=11, color="#a9d9df", weight="700"),
        _text(end + 34, box_top + 49, effect_lines, size=14, color="white", weight="600"),
    ]
    for index, (category, rows, sizes) in enumerate(zip(project.categories, groups, row_sizes)):
        upper = index % 2 == 0
        start = 36 + (index // 2) * column
        outer = top + 25 if upper else spine + extent - header - 15
        tip_x = start + column - 24
        outer_x = tip_x - 88
        bone_y = outer + header + 8 if upper else outer - 22
        output.append(
            f'<path d="M{outer_x} {bone_y} L{tip_x} {spine}" '
            'stroke="#78909c" stroke-width="2.5" fill="none"/>'
        )
        output.append(_text(start + 8, outer, _wrap(category.name, 36), size=16, weight="700"))
        y = bone_y + 24 if upper else bone_y - sum(sizes) + 10
        anchors = {}
        if not rows:
            output.append(
                _text(
                    start + 12, y if upper else bone_y - 30, ["No causes recorded"], color="#64748b"
                )
            )
        for (cause, level), row_height in zip(rows, sizes):
            lines = _wrap(f"{cause.id}: {cause.label}", 38)
            line_y = y + (len(lines) - 1) * 18 + 9
            diagonal_x = outer_x + (tip_x - outer_x) * (line_y - bone_y) / (spine - bone_y)
            label_x = start + 10 + level * 24
            if cause.parent_id is None:
                anchor_x = diagonal_x
                path = f"M{label_x} {line_y} H{anchor_x}"
            else:
                parent_x, parent_y = anchors[cause.parent_id]
                anchor_x = parent_x - 14
                path = f"M{label_x} {line_y} H{anchor_x} L{parent_x} {parent_y}"
            anchors[cause.id] = (anchor_x, line_y)
            if linked:
                output.append(f'<a href="#cause-{cause.id}">')
            output += [
                f"<g><title>{escape(cause.label)} [{cause.status}]</title>",
                f'<path d="{path}" stroke="{COLORS[cause.status]}" fill="none" stroke-width="1.4"/>',
                _text(label_x, y, lines, color=COLORS[cause.status]),
                "</g>",
            ]
            if linked:
                output.append("</a>")
            y += row_height
    legend_y = height - 52
    for index, (status, color) in enumerate(COLORS.items()):
        x = 34 + index * 170
        output += [
            f'<circle cx="{x}" cy="{legend_y - 4}" r="5" fill="{color}"/>',
            _text(x + 12, legend_y, [status]),
        ]
    output.append(
        _text(
            32,
            height - 20,
            ["Possible causes • Read branches toward the effect • Validate with evidence"],
            size=12,
        )
    )
    output.append("</g></svg>")
    return "\n".join(output)


def render_html(project: Analysis) -> str:
    summary = summarize(project)
    esc = escape
    sections = []
    for category in project.categories:
        details = []
        for cause, depth in project.descendants(category.id):
            evidence = [e for e in project.evidence if e.cause_id == cause.id]
            actions = [a for a in project.actions if a.cause_id == cause.id]
            evidence_html = (
                "".join(
                    f"<li><b>{e.relation}</b>: {esc(e.observation)}<br><small>Source: {esc(e.source)}</small></li>"
                    for e in evidence
                )
                or "<li>No evidence recorded.</li>"
            )
            actions_html = (
                "".join(
                    f"<li><b>{a.kind} · {a.status}</b>: {esc(a.description)}"
                    f"<br>Owner: {esc(a.owner) or 'Unassigned'}"
                    f"<br>Success criterion: {esc(a.success_criterion) or 'Not specified'}"
                    f"<br>Outcome: {esc(a.outcome) or 'Pending'}</li>"
                    for a in actions
                )
                or "<li>No actions recorded.</li>"
            )
            parent = (
                f'<a href="#cause-{cause.parent_id}">{cause.parent_id}</a>'
                if cause.parent_id
                else "Category branch"
            )
            details.append(
                f'<details class="cause" id="cause-{cause.id}" data-status="{cause.status}" open>'
                f'<summary><span class="badge" style="background:{COLORS[cause.status]}">{cause.status}</span> '
                f"{esc(cause.label)} <small>{cause.id}</small></summary>"
                f"<p>Parent: {parent} · Depth: {depth} · Investigation priority: {cause.priority or 'Unassigned'}</p>"
                f"<p><b>Mechanism:</b> {esc(cause.mechanism) or 'Not specified'}</p>"
                f"<p><b>Assessment:</b> {esc(cause.rationale) or 'Not assessed'}</p>"
                f"<h4>Evidence</h4><ul>{evidence_html}</ul><h4>Actions</h4><ul>{actions_html}</ul></details>"
            )
        sections.append(
            f"<section><h2>{esc(category.name)}</h2>{''.join(details) or '<p>No causes recorded.</p>'}</section>"
        )
    gaps = [
        f"{len(summary['without_evidence'])} causes without evidence",
        f"{len(summary['conflicting_evidence'])} causes with conflicting evidence",
        f"{len(summary['empty_categories'])} empty categories",
        f"{len(summary['open_actions'])} open actions",
    ]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(project.title)} — Ishikawa</title><style>
:root {{ color-scheme: light; }} * {{ box-sizing: border-box; }}
body {{ margin:0; font:16px/1.65 system-ui,sans-serif; color:#20344d; background:#f2f5f8; }}
main {{ max-width:1200px; margin:40px auto; padding:0 24px 60px; }}
h1 {{ font-size:36px; line-height:1.2; }} h2 {{ margin-top:32px; }}
.eyebrow {{ color:#087f6e; letter-spacing:.16em; font-size:12px; font-weight:700; }}
.effect {{ font-size:22px; }} .note,small {{ color:#53657a; }}
.diagram {{ overflow:auto; background:#f8fafc; border:1px solid #dce3ea; border-radius:12px; }}
.diagram svg {{ display:block; width:100%; height:auto; }} .diagram.expanded svg {{ width:auto; }}
.metrics {{ display:flex; flex-wrap:wrap; gap:12px; margin:24px 0; }}
.metrics span {{ background:white; border:1px solid #dce3ea; padding:12px 18px; border-radius:8px; }}
details {{ background:white; padding:18px 22px; border:1px solid #dce3ea; border-radius:10px; margin:12px 0; }}
summary {{ cursor:pointer; font-weight:600; }} .badge {{ color:white; padding:3px 8px; font-size:12px; border-radius:5px; }}
li {{ margin:10px 0; }} a {{ color:#087f6e; }} p,li {{ overflow-wrap:anywhere; white-space:pre-line; }}
input,select {{ font:inherit; padding:8px; border:1px solid #aebcca; border-radius:6px; max-width:100%; }}
.controls {{ display:flex; flex-wrap:wrap; gap:18px; }} [hidden] {{ display:none!important; }}
:target {{ outline:3px solid #087f6e; }}
@media print {{ .controls {{ display:none; }} .diagram svg, .diagram.expanded svg {{ width:100%; height:auto; }}
main {{ margin:0; }} details {{ break-inside:avoid; }} }}
</style></head><body><main><div class="eyebrow">ISHIKAWA / CAUSE AND EFFECT</div>
<h1>{esc(project.title)}</h1><p class="effect">{esc(project.effect)}</p><p>{esc(project.context)}</p>
<p class="note">{NOTE}</p><div class="metrics">{"".join(f"<span><b>{v}</b> {k}</span>" for k, v in summary["counts"].items())}</div>
<p class="controls"><label><input id="zoom" type="checkbox"> Full-size diagram (scroll to explore)</label></p>
<div class="diagram">{render_svg(project, linked=True)}</div>
<h2>Investigation gaps</h2><ul>{"".join(f"<li>{g}</li>" for g in gaps)}</ul>
<p>Priorities are user-assigned, from 1 (low) to 5 (high). Leaf causes are the ends of recorded why chains.</p>
<h2>Cause register</h2><div class="controls"><label>Search <input id="search" type="search"></label>
<label>Status <select id="status"><option value="">All</option>{"".join(f"<option>{s}</option>" for s in COLORS)}</select></label></div>
{"".join(sections)}<footer><p class="note">Generated locally with Ishikawa. Sources remain as supplied by the analyst.</p></footer>
</main><script>
const search=document.getElementById('search'), status=document.getElementById('status');
document.getElementById('zoom').addEventListener('change', event=>{{
document.querySelector('.diagram').classList.toggle('expanded', event.target.checked); }});
function filter() {{ document.querySelectorAll('.cause').forEach(el=>{{
el.hidden=!(el.textContent.toLowerCase().includes(search.value.toLowerCase()) && (!status.value || el.dataset.status===status.value));
}}); }}
search.addEventListener('input',filter); status.addEventListener('change',filter);
function reveal() {{ const el=document.getElementById(location.hash.slice(1)); if(el && el.matches('.cause')) {{
search.value=''; status.value=''; filter(); el.open=true; el.scrollIntoView(); }} }}
window.addEventListener('hashchange',reveal); reveal();
</script></body></html>"""


def render_markdown(project: Analysis) -> str:
    def md(value):
        value = escape(str(value), quote=False)
        for char in ("\\", "`", "*", "_", "[", "]", "#", "|", ">"):
            value = value.replace(char, "\\" + char)
        return value.replace("\n", " ")

    lines = [
        f"# {md(project.title)}",
        "",
        f"**Effect:** {md(project.effect)}",
        "",
        md(project.context),
        "",
        NOTE,
        "",
    ]
    for category in project.categories:
        lines += [f"## {md(category.name)}", ""]
        rows = project.descendants(category.id)
        if not rows:
            lines += ["No causes recorded.", ""]
        for cause, depth in rows:
            lines += [
                f"### {cause.id}: {md(cause.label)}",
                "",
                f"Status: {cause.status} · Parent: {cause.parent_id or category.id} · "
                f"Priority: {cause.priority or 'Unassigned'} · Depth: {depth}",
                "",
                f"Mechanism: {md(cause.mechanism) or 'Not specified'}",
                "",
                f"Assessment: {md(cause.rationale) or 'Not assessed'}",
                "",
                "Evidence:",
                "",
            ]
            evidence = [e for e in project.evidence if e.cause_id == cause.id]
            lines += [
                f"- {e.relation}: {md(e.observation)} (source: {md(e.source)})" for e in evidence
            ] or ["- None recorded."]
            lines += ["", "Actions:", ""]
            actions = [a for a in project.actions if a.cause_id == cause.id]
            lines += [
                f"- {a.kind} [{a.status}]: {md(a.description)}; "
                f"owner: {md(a.owner) or 'Unassigned'}; "
                f"success criterion: {md(a.success_criterion) or 'Not specified'}; "
                f"outcome: {md(a.outcome) or 'Pending'}"
                for a in actions
            ] or ["- None recorded."]
            lines.append("")
    return "\n".join(lines)
