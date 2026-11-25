# -*- coding: utf-8 -*-
"""Single-source status snapshot generator for DpsMeter.

Reads facts directly from the repository (BuildInfo.cs, DpsMeter.csproj, Contribution.cs,
deployed DpsMeter.dll, BehaviorTests/Program.cs, tests/negative_control.py, latest acceptance_*,
live exports directory) and emits a compact machine-readable JSON snapshot plus an optional
human-readable Markdown table so status facts never have to be hand-copied across four giant files.

Usage:
  python _dpsm_work/status_snapshot.py [--write] [--markdown] [--selftest]
ASCII-only stdout (GBK console). Exit: 0 ok / 1 error.
"""
from __future__ import print_function
import argparse, glob, hashlib, io, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_JSON = os.path.join(HERE, "STATUS-SNAPSHOT.json")


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with io.open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def collect():
    bi = io.open(os.path.join(HERE, "src", "BuildInfo.cs"), encoding="utf-8").read()
    cs = io.open(os.path.join(HERE, "src", "DpsMeter.csproj"), encoding="utf-8").read()
    ct = io.open(os.path.join(HERE, "src", "Output", "Contribution.cs"), encoding="utf-8").read()
    bt = io.open(os.path.join(HERE, "tests", "BehaviorTests", "Program.cs"), encoding="utf-8").read()
    nc = io.open(os.path.join(HERE, "tests", "negative_control.py"), encoding="utf-8").read()

    v_bi = (re.search(r'Version\s*=\s*"([0-9.]+)"', bi) or [None, None])[1]
    v_cs = (re.search(r"<Version>([^<]+)</Version>", cs) or [None, None])[1]
    schema = (re.search(r'schemaVersion\\":\\"([^\\"]+)', ct) or [None, None])[1]
    method = (re.search(r'"method\\":\\"([^\\"]+)', ct) or [None, None])[1]
    cases = int((re.search(r"ExpectedCases\s*=\s*(\d+)", bt) or [None, 0])[1])
    m_block = re.search(r"MUTATIONS\s*=\s*\[(.*?)\n\]", nc, re.S)
    mutations = len(re.findall(r'dict\(name="[^"]+",\s*file="', m_block.group(1) if m_block else nc))

    dll = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter", "DpsMeter.dll")
    dll_info = None
    if os.path.isfile(dll):
        h = sha256_file(dll)
        dll_info = {"path": "BepInEx/plugins/DpsMeter/DpsMeter.dll", "bytes": os.path.getsize(dll),
                    "sha256": h, "prefix8": h[:8]}

    exports_dir = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter", "exports")
    exp_files = sorted(glob.glob(os.path.join(exports_dir, "battle_*.json"))) if os.path.isdir(exports_dir) else []
    by_ver, by_quest = {}, {}
    for p in exp_files:
        head = io.open(p, "rb").read(512).decode("utf-8", "replace")
        mv = re.search(r'"version"\s*:\s*"([0-9.]+)"', head)
        mq = re.search(r'"quest"\s*:\s*(\d+)', head)
        v = mv.group(1) if mv else "?"
        q = mq.group(1) if mq else "?"
        by_ver[v] = by_ver.get(v, 0) + 1
        by_quest[q] = by_quest.get(q, 0) + 1

    acc_dirs = sorted(
        [d for d in glob.glob(os.path.join(HERE, "acceptance_*")) if os.path.isdir(d)],
        key=lambda d: os.path.getmtime(d),
    )
    latest_acc = os.path.basename(acc_dirs[-1]) if acc_dirs else None

    src_cs = [
        p for p in glob.glob(os.path.join(HERE, "src", "**", "*.cs"), recursive=True)
        if "\\bin\\" not in p and "\\obj\\" not in p and "/bin/" not in p and "/obj/" not in p
    ]

    return {
        "schema": "status-snapshot/1",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": {"buildInfo": v_bi, "csproj": v_cs, "agree": bool(v_bi and v_bi == v_cs)},
        "contribution": {"schemaVersion": schema, "method": method},
        "deployedDll": dll_info,
        "tests": {"behaviorCases": cases, "mutations": mutations},
        "source": {"csFiles": len(src_cs)},
        "latestAcceptance": latest_acc,
        "liveExports": {
            "total": len(exp_files),
            "quest411001": by_quest.get("411001", 0),
            "quest9999": by_quest.get("9999", 0),
            "otherQuests": len(exp_files) - by_quest.get("411001", 0) - by_quest.get("9999", 0),
            "byVersion": dict(sorted(by_ver.items())),
        },
    }


def render_markdown(snap):
    dll = snap.get("deployedDll") or {}
    ex = snap.get("liveExports") or {}
    lines = [
        "| Key | Value |",
        "|---|---|",
        "| Version | %s (csproj agree=%s) |" % (snap["version"]["buildInfo"], snap["version"]["agree"]),
        "| Contribution | schema %s / method %s |" % (snap["contribution"]["schemaVersion"], snap["contribution"]["method"]),
        "| Deployed DLL | %s... (%s B) |" % (dll.get("prefix8", "-"), dll.get("bytes", 0)),
        "| BehaviorTests | %d cases |" % snap["tests"]["behaviorCases"],
        "| NegativeControl | %d mutations |" % snap["tests"]["mutations"],
        "| Source .cs | %d files |" % snap["source"]["csFiles"],
        "| Latest Acceptance | %s |" % snap["latestAcceptance"],
        "| Live Exports | %d (411001=%d, 9999=%d, other=%d) |" % (
            ex.get("total", 0), ex.get("quest411001", 0), ex.get("quest9999", 0), ex.get("otherQuests", 0)),
    ]
    return "\n".join(lines)


def selftest():
    snap = collect()
    checks = [
        ("version agrees between BuildInfo.cs and DpsMeter.csproj", snap["version"]["agree"]),
        ("behaviorCases > 1000", snap["tests"]["behaviorCases"] > 1000),
        ("mutations > 200", snap["tests"]["mutations"] > 200),
        ("deployedDll sha256 present", bool((snap.get("deployedDll") or {}).get("sha256"))),
        ("markdown renders cleanly", "Version" in render_markdown(snap)),
    ]
    bad = 0
    for label, ok in checks:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", label))
        if not ok:
            bad += 1
    print("status_snapshot selftest: %d case(s), %d failed" % (len(checks), bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="Generate single-source DpsMeter status snapshot")
    ap.add_argument("--write", action="store_true", help="write _dpsm_work/STATUS-SNAPSHOT.json")
    ap.add_argument("--markdown", action="store_true", help="print compact ASCII Markdown table")
    ap.add_argument("--selftest", action="store_true", help="verify snapshot extraction")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    snap = collect()
    if a.write:
        io.open(OUT_JSON, "w", encoding="utf-8").write(json.dumps(snap, ensure_ascii=True, indent=2, sort_keys=True) + "\n")
        print("wrote %s" % OUT_JSON)
    if a.markdown:
        print(render_markdown(snap))
    elif not a.write:
        print(json.dumps(snap, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
