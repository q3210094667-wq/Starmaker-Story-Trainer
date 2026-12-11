# -*- coding: utf-8 -*-
"""Export the character table to JSON (handy for review / issue reports).

Usage:
    python tools/dump_chars.py --out chars.json
"""

import argparse
import importlib.util
import json
import os
import sys


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.join(repo, "src", "save-editor", "starmaker_save_editor.py"))
    ap.add_argument("--out", default="chars.json")
    args = ap.parse_args(argv)

    spec = importlib.util.spec_from_file_location("starmaker_tables", args.source)
    m = importlib.util.module_from_spec(spec)
    sys.modules["starmaker_tables"] = m
    spec.loader.exec_module(m)

    fields = ("key", "cn", "en", "match", "done", "solo", "share", "fail")
    rows = [{k: c.get(k) for k in fields} for c in m.CHARACTERS]
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("[+] %s  (%d characters)" % (args.out, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
