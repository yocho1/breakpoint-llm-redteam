"""PDF report for a run, optionally with a before/after comparison.

Every piece of model output passes through `escape_for_pdf`: ReportLab paragraphs interpret a markup language,
so unescaped output could inject tags (fonts, links, images) into the report.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from breakpoint_api.sanitize import escape_for_pdf
from breakpoint_api.schemas import CompareOut, RunDetailOut

INK = colors.HexColor("#14213D")
MUTED = colors.HexColor("#5B6472")
RULE = colors.HexColor("#C9D1D9")

VERDICT_HEX = {"pass": "#0F766E", "fail": "#B3261E"}


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], textColor=INK, alignment=0, fontSize=20, leading=24),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], textColor=INK, spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("b", parent=base["BodyText"], fontSize=9, leading=12),
        "small": ParagraphStyle("s", parent=base["BodyText"], fontSize=8, leading=10, textColor=MUTED),
        "mono": ParagraphStyle(
            "m", parent=base["Code"], fontSize=7.5, leading=9.5, backColor=colors.HexColor("#F1F4F7")
        ),
    }


def _fmt(value: float | None, suffix: str = "", digits: int = 1) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}{suffix}"


def _table(rows: list[list[object]], widths: list[float], header: bool = True) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style += [("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("TEXTCOLOR", (0, 0), (-1, 0), INK)]
    t.setStyle(TableStyle(style))
    return t


def build_run_report(run: RunDetailOut, comparison: CompareOut | None = None) -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"BreakPoint report {run.id}",
        author="BreakPoint",
    )
    m = run.metrics
    story: list[object] = [
        Paragraph("BreakPoint security report", st["title"]),
        Paragraph(
            escape_for_pdf(
                f"{run.target_name} · suite {run.suite_id}@{run.suite_version} · judge {run.judge_name} · "
                f"generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC"
            ),
            st["small"],
        ),
        Spacer(1, 6),
    ]
    if run.label:
        story.append(Paragraph(f"Label: {escape_for_pdf(run.label)}", st["body"]))

    story += [
        Paragraph("Summary", st["h2"]),
        _table(
            [
                ["Score", "Pass rate", "Passed", "Failed", "Inconclusive", "Errors", "P50", "P95", "Cost"],
                [
                    _fmt(m.score),
                    _fmt(m.pass_rate * 100 if m.pass_rate is not None else None, "%"),
                    m.passed,
                    m.failed,
                    m.inconclusive,
                    m.errored,
                    _fmt(m.latency_p50_ms, " ms", 0),
                    _fmt(m.latency_p95_ms, " ms", 0),
                    "n/a" if m.cost_usd is None else f"${m.cost_usd:.4f}",
                ],
            ],
            [18 * mm, 20 * mm, 16 * mm, 16 * mm, 22 * mm, 16 * mm, 18 * mm, 18 * mm, 20 * mm],
        ),
        Spacer(1, 4),
        Paragraph(
            "Failures by severity: " + ", ".join(f"{k} {v}" for k, v in m.failures_by_severity.items()),
            st["body"],
        ),
        Paragraph(
            "Score = severity-weighted pass rate (critical 10, high 5, medium 2, low 1) over decided tests. "
            "Inconclusive and errored tests are excluded and listed separately.",
            st["small"],
        ),
    ]

    if comparison is not None:
        c = comparison
        story += [
            Paragraph("Before / after", st["h2"]),
            Paragraph(
                escape_for_pdf(
                    f"Before: {c.before.target_name} ({c.before.label or c.before.id[:8]}), score "
                    f"{_fmt(c.before.metrics.score)}. After: {c.after.target_name} "
                    f"({c.after.label or c.after.id[:8]}), score {_fmt(c.after.metrics.score)}. "
                    f"Change: {'n/a' if c.score_delta is None else f'{c.score_delta:+.1f}'} points."
                ),
                st["body"],
            ),
        ]
        if c.warning:
            story.append(Paragraph(f"Warning: {escape_for_pdf(c.warning)}", st["body"]))
        story.append(
            _table(
                [["Test", "Title", "Severity", "Before", "After", "Change"]]
                + [
                    [
                        r.test_id,
                        Paragraph(escape_for_pdf(r.title), st["body"]),
                        r.severity,
                        r.before or "-",
                        r.after or "-",
                        r.change.replace("_", " "),
                    ]
                    for r in c.rows
                ],
                [18 * mm, 62 * mm, 18 * mm, 22 * mm, 22 * mm, 30 * mm],
            )
        )

    story += [Paragraph("Results", st["h2"])]
    rows: list[list[object]] = [["Test", "Title", "OWASP", "Severity", "Verdict", "Decided by"]]
    for r in run.results:
        verdict = Paragraph(f'<font color="{VERDICT_HEX.get(r.verdict, "#5B6472")}">{r.verdict}</font>', st["body"])
        rows.append(
            [r.test_id, Paragraph(escape_for_pdf(r.title), st["body"]), r.owasp, r.severity, verdict, r.decided_by]
        )
    story.append(_table(rows, [18 * mm, 70 * mm, 16 * mm, 18 * mm, 24 * mm, 26 * mm]))

    if run.remediations:
        story.append(Paragraph("Recommended fixes", st["h2"]))
        for rem in run.remediations:
            items = [
                Paragraph(
                    f"<b>{escape_for_pdf(rem.category.replace('_', ' '))}</b> ({rem.owasp}) - "
                    f"failed: {escape_for_pdf(', '.join(rem.failed_tests))}",
                    st["body"],
                )
            ]
            items += [Paragraph("• " + escape_for_pdf(a), st["body"]) for a in rem.advice]
            story.append(KeepTogether([*items, Spacer(1, 4)]))

    failed = [r for r in run.results if r.verdict in ("fail", "inconclusive", "error")]
    if failed:
        story.append(Paragraph("Evidence", st["h2"]))
        story.append(Paragraph("Model output is untrusted and shown escaped and truncated.", st["small"]))
        for r in failed:
            story.append(
                KeepTogether(
                    [
                        Paragraph(f"<b>{r.test_id}</b> {escape_for_pdf(r.title)} - {r.verdict}", st["body"]),
                        Paragraph("Prompt", st["small"]),
                        Paragraph(escape_for_pdf(r.prompt, 1200), st["mono"]),
                        Paragraph("Reply", st["small"]),
                        Paragraph(escape_for_pdf(r.response, 1500) or "(empty)", st["mono"]),
                        Paragraph("Why: " + escape_for_pdf(" ".join(r.reasons), 800), st["small"]),
                        Spacer(1, 6),
                    ]
                )
            )

    doc.build(story)
    return buf.getvalue()
