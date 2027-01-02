"""Documents get moved. A link that leads nowhere should fail here, not in front of a reader."""

import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(not (ROOT / "docs").exists(), reason="the documents are not in this copy of the project")
def test_every_link_between_documents_leads_somewhere():
    pages = [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]
    links = [(page, target) for page in pages
             for target in re.findall(r"\]\(([^)#\s]+)[^)]*\)", page.read_text(encoding="utf-8")) if "://" not in target]
    assert len(links) > 20
    assert not [f"{page.relative_to(ROOT)}: {target}" for page, target in links if not (page.parent / target).exists()]


@pytest.mark.skipif(not (ROOT / "docs").exists(), reason="the documents are not in this copy of the project")
def test_the_gap_register_is_complete_and_the_audit_pages_show_it():
    register = runpy.run_path(str(ROOT / "docs" / "audits" / "render.py"))
    gaps = register["load"]()
    assert len(gaps) >= 38 and register["problems"](gaps) == []
    for page, text in register["pages"]().items():
        assert page.read_text(encoding="utf-8") == text, f"{page.name} is out of date: python docs/audits/render.py"
    shown = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "docs" / "audits").glob("*.md"))
    assert [id for id in gaps if f"### {id}:" not in shown] == []
    named = set(re.findall(r"tests?/(?:audit/)?(test_\w+)\.py", "".join(g.get("proof", "") for g in gaps.values())))
    assert not [n for n in named if not list((ROOT / "backend" / "tests").rglob(f"{n}.py"))]
