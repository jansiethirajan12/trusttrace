"""Writes the gap lists into the audit pages, from the one register in gaps.toml:

    python docs/audits/render.py

A page marks the place with <!-- gaps G-IAM --> (that group) or <!-- summary --> (all). A test compares pages and register.
"""

import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUPS = {"ARC": "Architecture", "SEC": "Cybersecurity", "IAM": "Identity and access", "RSK": "Technology risk",
          "BMC": "Controls", "APP": "Application governance", "PRJ": "Project and change", "ISS": "Issues and exceptions",
          "TPR": "Third parties", "RES": "Resilience", "EVI": "Evidence and data", "UX": "User experience",
          "REC": "Recruiter credibility"}
FIELDS = {"current": "Today", "expected": "Expected", "matters": "Why it matters", "consequence": "Consequence",
          "fix": "Fix", "approach": "How", "needs": "Depends on", "accept": "Accepted when", "test": "Test"}
SEVERITIES = ["Critical", "High", "Medium", "Low", "Enhancement"]
STATUSES = ["open", "partly", "fixed", "verified"]


def load() -> dict[str, dict]:
    return tomllib.loads((HERE / "gaps.toml").read_text(encoding="utf-8"))


def problems(gaps: dict[str, dict]) -> list[str]:
    """What makes the register itself untrustworthy."""
    out = []
    for id, g in gaps.items():
        missing = [f for f in ("title", "severity", "phase", "status", *FIELDS) if g.get(f) in (None, "")]
        out += [f"{id}: {f} is missing" for f in missing]
        if id.split("-")[1] not in GROUPS or g.get("severity") not in SEVERITIES or g.get("status") not in STATUSES:
            out.append(f"{id}: unknown group, severity or status")
        if g.get("status") != "open" and not g.get("proof"):
            out.append(f"{id}: says {g['status']} without naming a proof")
        out += [f"{id}: depends on unknown {n}" for n in re.findall(r"G-\w+-\d+", g.get("needs", "")) if n not in gaps]
    return out


def block(id: str, g: dict) -> str:
    lines = [f"### {id}: {g['title']}", "",
             f"**{g['severity']}**, {GROUPS[id.split('-')[1]].lower()}, planned for Phase {g['phase']}, status: **{g['status']}**", ""]
    lines += [f"- **{label}:** {g[f]}" for f, label in FIELDS.items()]
    if g.get("proof"):
        lines.append(f"- **Shown by:** {g['proof']}")
    return "\n".join(lines)


def summary(gaps: dict[str, dict]) -> str:
    by = Counter((g["severity"], g["status"]) for g in gaps.values())
    rows = ["| Severity | " + " | ".join(STATUSES) + " |", "|---|" + "---|" * len(STATUSES)]
    rows += [f"| {s} | " + " | ".join(str(by[s, st]) for st in STATUSES) + " |" for s in SEVERITIES]
    rows += ["", "| Gap | Severity | What | Phase | Status |", "|---|---|---|---|---|"]
    for id, g in sorted(gaps.items(), key=lambda x: (SEVERITIES.index(x[1]["severity"]), x[1]["phase"], x[0])):
        rows.append(f"| {id} | {g['severity']} | {g['title']} | {g['phase']} | {g['status']} |")
    return "\n".join(rows)


def render(text: str, gaps: dict[str, dict]) -> str:
    def fill(found: re.Match) -> str:
        groups = found[1].split()
        if groups == ["summary"]:
            body = summary(gaps)
        else:
            body = "\n\n".join(block(i, g) for i, g in gaps.items() if i.rsplit("-", 1)[0] in groups[1:])
        return f"<!-- {found[1]} -->\n{body}\n<!-- end -->"

    return re.sub(r"<!-- (gaps [\w -]+?|summary) -->\n(?:.*?\n)??<!-- end -->", fill, text, flags=re.S)


def pages() -> dict[Path, str]:
    gaps = load()
    return {p: render(p.read_text(encoding="utf-8"), gaps) for p in sorted(HERE.glob("*.md"))}


if __name__ == "__main__":
    if wrong := problems(load()):
        sys.exit("\n".join(wrong))
    for page, text in pages().items():
        page.write_text(text, encoding="utf-8", newline="\n")
