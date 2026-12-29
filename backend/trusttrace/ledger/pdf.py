"""Draws an investigation package as a PDF for people. The JSON file stays the exact version for programs."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK, MUTED, LINE = colors.HexColor("#1b1f24"), colors.HexColor("#5a6470"), colors.HexColor("#c9d0d8")
TEXT = ParagraphStyle("text", fontName="Helvetica", fontSize=9, leading=12.5, textColor=INK, spaceAfter=3, splitLongWords=1)
SMALL = ParagraphStyle("small", TEXT, fontSize=7.5, leading=9.5, textColor=MUTED)
CELL = ParagraphStyle("cell", TEXT, fontSize=7.5, leading=9.5, spaceAfter=0, wordWrap="CJK")  # breaks long ids anywhere
HEAD = ParagraphStyle("head", CELL, fontName="Helvetica-Bold")
TITLE = ParagraphStyle("title", TEXT, fontName="Helvetica-Bold", fontSize=17, leading=22)
H2 = ParagraphStyle("h2", TEXT, fontName="Helvetica-Bold", fontSize=12, leading=16, spaceBefore=12, spaceAfter=5)
WIDTH = A4[0] - 36 * mm


def _p(value: object, style: ParagraphStyle = TEXT) -> Paragraph:
    """Text from logs is never trusted: without escaping, a name containing <b> or <img> would be read as layout.

    The built-in fonts know Western European letters only. Anything else is written as its code, never dropped.
    """
    text = "none" if value is None or value == "" else str(value)
    return Paragraph(escape(text.encode("cp1252", "backslashreplace").decode("cp1252")), style)


def _h(text: str) -> list:
    """A heading that never stands alone at the bottom of a page."""
    return [CondPageBreak(30 * mm), _p(text, H2)]


def _table(rows: list[list[object]], widths: list[float], header: bool = True) -> Table:
    drawn = [[_p(c, HEAD if header and not i else CELL) for c in row] for i, row in enumerate(rows)]
    return Table(drawn, [w * WIDTH for w in widths], repeatRows=int(header), hAlign="LEFT", style=TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))


def _words(code: str) -> str:
    return code.replace("_", " ").replace("-", " ")


def _when(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d %b %Y, %H:%M UTC")


def _evidence(ids: list[str], show: int = 6) -> Paragraph:
    more = f" and {len(ids) - show} more, all listed at the end" if len(ids) > show else ""
    return _p("Evidence: " + (", ".join(ids[:show]) or "no single record") + more, SMALL)


def _relationships(items: list[dict]) -> list:
    out = []
    for r in items:
        sure = f", {r['confidence']:.0%} confidence" if r["confidence"] < 1 else ""
        out += [_p(f"{r['from']} {_words(r['kind'])} {r['to']}{sure}. {r['explanation']}."), _evidence(r["evidence"])]
    return out


def _outcome(o: dict) -> list:
    effect = f"Exposure {o['exposure_before']:g} -> {o['exposure_after']:g}, routes {o['paths_before']} -> {o['paths_after']}."
    stops = "; ".join(o["work_broken"])
    work = f"Known work that would stop: {stops}." if stops else "No known work would stop."
    return [_p(f"Recommended: {o['action']}"), _p(f"{effect} {work}")]


def _identity(f: dict) -> list:
    seen, calc, sim = f["observed"], f["calculated"], f["simulated"]
    out = [*_h("Observed: what the records and logs show")]
    for i in seen["issues"]:
        sure = f"Severity {i['severity']}, confidence {i['confidence']:.0%}. {i['why']}" if "why" in i else ""
        out += [_p(f"{_words(i['rule'])}: {i['detail']}."), *([_p(sure, SMALL)] if sure else []), _evidence(i["evidence"])]
    out += _relationships(seen["relationships"])
    for x in seen["lineage"]:
        end = f" The approval ends at {x['approval_lost_at']}." if x["approval_lost_at"] else ""
        out += [_p(f"{x['permission']}, used {x['times_used']} times: {' -> '.join(x['chain'])}.{end}"),
                _evidence(x["evidence"])]
    if f["inferred"]["relationships"]:
        out += [*_h("Inferred: deduced from patterns, not proven"), *_relationships(f["inferred"]["relationships"])]
    out += [*_h("Calculated from it"), _table([
        ["Share of its authority without a valid approval", f"{calc['authority_inflation']:.0%}"],
        ["Trust drift, 0 to 100", calc["drift"]["score"]], ["Trust debt points", calc["trust_debt"]]], [0.6, 0.4], False)]
    if calc["drift"]["timeline"]:
        out += [Spacer(1, 6), _table([["Date", "Drift event"]] + [
            [_when(s["date"])[:11], s["detail"]] for s in calc["drift"]["timeline"]], [0.16, 0.84])]
    least = " or more" if sim["path_count_is_minimum"] else ""
    out += [*_h("Simulated: what a takeover of this identity could reach"),
            _p(f"{sim['path_count']}{least} routes to: {', '.join(sim['targets']) or 'nothing sensitive'}.")]
    out += [_p(" -> ".join(p["nodes"]), SMALL) for p in sim["paths"][:5]]
    if len(sim["paths"]) > 5:
        out.append(_p("Five example routes are shown. The JSON package holds more.", SMALL))
    if impact := sim.get("business_impact"):  # entries recorded before Phase 3 do not have it
        services = [f"{x['id']} (criticality {x['criticality']})" for x in impact["services_disrupted"]]
        lines = (("Services it could disrupt", services),
                 ("Data it could read", [f"{x['id']} ({x['data_class']})" for x in impact["data_exposed"]]),
                 ("Depends on what it could change", [x["id"] for x in impact["would_feel_it"]]))
        out += [*_h("Simulated: what that would mean for the business"),
                _table([[name, ", ".join(items) or "none"] for name, items in lines], [0.32, 0.68], False)]
    return out + (_outcome(sim["recommendation"]) if sim["recommendation"] else [_p("No fix was recommended.")])


def _assessment(f: dict) -> list:
    i, safer = f["impact"], f["safer_version"]
    out = [*_h("Verdict"), _p(f"{f['verdict']}. Judged by {f.get('judged_by', 'built-in rules')}."),
           *_h("Security gates"), _table([["Gate", "Result", "Reasons"]] + [
               [g["title"], g["status"], "; ".join(g["reasons"]) or "-"] for g in f["gates"]], [0.32, 0.14, 0.54]),
           *_h("Simulated: what the change would do"),
           _p(f"Exposure added {i['added_exposure']:g}, removed {i['removed_exposure']:g}.")]
    out += [_p(f"{r['identity']}: exposure {r['before']:g} -> {r['after']:g}, newly reaching "
               f"{', '.join(r['new_targets']) or 'nothing sensitive'}.") for r in i["reach"]]
    out += [_p(f"Work that would stop: {w['name']}.") for w in i["disruption"]["work_that_stops"]]
    out += [*_h("Required evidence"), _table([["Kind", "About", "Status"]] + [
        [_words(e["kind"]), e["about"], e["status"]] for e in f["required_evidence"]], [0.2, 0.64, 0.16])]
    if safer:
        out += [*_h("A safer version of the same plan"), *[_p(f"- {c['suggestion']}.") for c in safer["changes"]],
                _p(f"Exposure added would then be {safer['added_exposure']:g}, with the verdict: {safer['verdict']}.")]
    return out


def _records(package: dict) -> list:
    out = [*_h("Source records")]
    rows = [["Record", "Kind", "Content"]]
    for r in package["source_records"]:
        content = "; ".join(f"{_words(k)}: {', '.join(map(str, v)) if isinstance(v, list) else v}" for k, v in r.items()
                            if k not in ("id", "kind") and v not in (None, "", []))
        rows.append([r["id"], r["kind"], content])
    out.append(_table(rows, [0.15, 0.11, 0.74]) if len(rows) > 1 else _p("This entry cites no single records."))
    if package["records_not_found"]:
        out.append(_p("Cited but not found: " + ", ".join(package["records_not_found"])))
    return out


def to_pdf(package: dict) -> bytes:
    entry, check = package["entry"], package["integrity"]
    f, saved = entry["payload"]["finding"], entry["payload"]
    about = f.get("identity") or f["name"]
    state = "yes" if check["entry_unchanged"] and check["ledger_intact"] else "NO"
    altered = check["altered_records"]
    records = (f"NO: {', '.join(altered)}" if altered else "yes" if saved.get("evidence_hashes")
               else "not known: recorded before this was checked")
    parts = [
        _p("Investigation package", TITLE), _p(f"{f['id']}: {about}"), _p(package["warning"], SMALL), Spacer(1, 6),
        _table([["Recorded", f"{_when(entry['recorded_at'])} by {saved['recorded_by']}"], ["Ledger entry", entry["seq"]],
                ["Company snapshot", saved["snapshot"]], ["State of the company", _when(f["assessed_at"])],
                ["Exported", f"{_when(package['exported_at'])} by {package['exported_by']}"],
                ["Ledger intact at export", f"{state}: {check['message']}"], ["Source records unchanged", records],
                ["Hash of this entry", entry["hash"]]],
               [0.26, 0.74], False),
        *(_identity(f) if "identity" in f else _assessment(f)),
        *_h("Assumptions"), *[_p(f"- {a}") for a in f["assumptions"]], *_records(package),
        *_h("How to check this document"), _p(check["covered"]), _p(check["limit"]),
        _p("The JSON version of this package can be checked without access to TrustTrace: "
           "python -m trusttrace.manage check-package FILE"),
        _table([["Previous entry", entry["previous"]], ["This entry", entry["hash"]],
                ["Latest entry at export", check["ledger_head"]]], [0.26, 0.74], False)]

    def footer(page, doc) -> None:
        page.setFont("Helvetica", 7.5)
        page.setFillColor(MUTED)
        page.drawString(18 * mm, 10 * mm, f"TrustTrace, fictional data. Entry {entry['seq']}, hash {entry['hash'][:16]}")
        page.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")

    out = BytesIO()
    SimpleDocTemplate(out, pagesize=A4, title=f"Investigation package {f['id']}", author=saved["recorded_by"],
                      leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      ).build(parts, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
