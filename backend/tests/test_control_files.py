"""Files that somebody hands in as evidence: few kinds, checked by their content, and a name that can never be a path."""

import pytest

from trusttrace.governance.controls.files import LARGEST, checked_file
from trusttrace.governance.model import Refused


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("sheet.pdf", b"%PDF-1.7 x"),
        ("a b (2).PNG", b"\x89PNG\r\n\x1a\nx"),
        ("list.csv", "é;1\n".encode()),
        ("x.jpg", b"\xff\xd8\xff\xe0"),
    ],
)
def test_honest_files_are_stored_with_their_fingerprint(name, content):
    got = checked_file(name, content)
    assert got["file"] == content and len(got["sha256"]) == 64 and got["file_size"] == len(content)


@pytest.mark.parametrize(("name", "content", "says"), [
    ("sheet.pdf", b"MZ\x90", "not a pdf"), ("run.exe", b"MZ", "ends with"), ("page.html", b"<script>", "ends with"),
    ("../../etc/x.txt", b"x", "file name"), ("a\\b.txt", b"x", "file name"), (".txt", b"x", "file name"),
    ("a.pdf.exe", b"%PDF-", "ends"),
    ("x\r\nSet-Cookie.txt", b"x", "file name"), ("x.txt", b"", "empty"), ("x.txt", b"\xff\xfe", "plain text"),
    ("x.csv", b"a\x00b", "plain text"),
    ("x.txt", b"a" * (LARGEST + 1), "600 kB"),
])  # fmt: skip
def test_other_files_are_refused(name, content, says):
    with pytest.raises(Refused, match=says):
        checked_file(name, content)
