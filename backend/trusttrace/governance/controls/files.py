"""Files that belong to evidence. Anything may be wrong with a file from outside, so little is allowed and nothing opened."""

from __future__ import annotations

import hashlib
import re

from ..model import Refused

LARGEST = 600_000  # bytes
SAFE_NAME = re.compile(r"[\w][\w .()-]{0,98}\.(\w{1,5})")
# ending: what the file has to start with. Text files have no such mark, so they must really be text
STARTS = {"pdf": b"%PDF-", "png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "csv": None, "txt": None}


def checked_file(name: str, content: bytes) -> dict:
    """What is stored about a file, or why it is refused. The name is only a label: it never becomes a path."""
    found = SAFE_NAME.fullmatch(name)
    ending = found and found[1].lower()
    if ending not in STARTS:
        raise Refused(f"a file name has letters, digits, spaces and dashes, and ends with: {', '.join(STARTS)}")
    if not content:
        raise Refused("the file is empty")
    if len(content) > LARGEST:
        raise Refused(f"a file can have {LARGEST // 1000} kB at most. Name the place of a larger one instead")
    start = STARTS[ending]
    if start and not content.startswith(start):
        raise Refused(f"the content is not a {ending} file")
    if start is None:
        try:
            plain = content.decode("utf-8")
        except UnicodeDecodeError:
            plain = "\x00"
        if "\x00" in plain:
            raise Refused(f"a {ending} file must be plain text in UTF-8")
    return {"file_name": name, "file": content, "file_size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
