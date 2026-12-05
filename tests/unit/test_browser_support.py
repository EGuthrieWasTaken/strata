"""The browser tests read what Node prints as UTF-8, whatever the platform's locale.

The nightly's `browser (windows-latest)` job failed every night on this. `subprocess.run(text=True)`
decodes with the locale, which is cp1252 on Windows, and the page's back link `←` is `e2 86 90` in
UTF-8, where `0x90` means nothing in cp1252. The reader thread died, `stdout` came back `None`, and
the test failed on `None.strip()` without the report it had run Node to get.

A Linux or macOS parent has a UTF-8 locale and could not show it, so the parent here is made to have
one that cannot read UTF-8.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

# Python coerces the C locale to UTF-8 and has a UTF-8 mode; both are switched off, so the parent
# decodes with ASCII, as a Windows parent decodes with cp1252.
NARROW_LOCALE = {"LC_ALL": "C", "LANG": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"}

PROBE = r"""
from tests.browser.support import run_node

done = run_node(["-e", "console.log('\\u2190 back')"], timeout=60)
print(ascii(done.stdout))
"""


def test_node_output_is_read_as_utf8_in_a_parent_whose_locale_cannot() -> None:
    done = subprocess.run(
        [sys.executable, "-c", PROBE],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env={**os.environ, **NARROW_LOCALE, "PYTHONPATH": str(ROOT)},
        timeout=120,
    )
    assert "\\u2190 back" in done.stdout, done.stdout + done.stderr
