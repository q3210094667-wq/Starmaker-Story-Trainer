# -*- coding: utf-8 -*-
"""CI guard: Data.g.cs must match the Python tables.

Regenerates Data.g.cs into a temp file and compares it with the committed one,
ignoring comment lines. Exit code 1 on drift, with a short diff.

Usage:
    python tools/check_data_sync.py
"""

import difflib
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TARGET = os.path.join(REPO, "src", "live-plugin", "Data.g.cs")


def strip_comments(text):
    return [ln for ln in text.splitlines() if not ln.lstrip().startswith("//")]


def main():
    if not os.path.isfile(TARGET):
        print("[x] missing %s" % TARGET)
        return 1
    fd, tmp = tempfile.mkstemp(suffix=".cs")
    os.close(fd)
    try:
        rc = subprocess.call([sys.executable, os.path.join(HERE, "gen_char_data.py"), "--out", tmp])
        if rc != 0:
            print("[x] gen_char_data.py failed")
            return rc
        a = strip_comments(open(TARGET, encoding="utf-8").read())
        b = strip_comments(open(tmp, encoding="utf-8").read())
        if a == b:
            print("[+] Data.g.cs is in sync with the Python tables")
            return 0
        print("[x] Data.g.cs is OUT OF SYNC - run: python tools/gen_char_data.py")
        for line in list(difflib.unified_diff(a, b, "committed", "generated", lineterm=""))[:40]:
            print(line)
        return 1
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
