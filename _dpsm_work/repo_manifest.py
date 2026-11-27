# -*- coding: utf-8 -*-
"""RF0: the machine-readable half of the local Git baseline.

.gitignore decides what a COMMIT may contain; this script records what the
baseline IS, including the heavy inputs a commit deliberately excludes
(REFACTOR-PLAN-POST-1.7.11.md section 5.3: "Git does not replace DLL rollback
or the corpus snapshot"). It binds together the seven things a later batch has
to be able to restore or account for:

  version pair       src/BuildInfo.cs vs src/DpsMeter.csproj
  deployed DLL       the running plugin binary, by SHA256
  rollback anchor    the previous version's .bak, by SHA256
  config             dev.dpsmeter.cfg + every boolean switch value
  tools              every git-tracked file, so "restore the baseline" is
                     checkable file by file (380 files, ~10 MB)
  corpus             every battle_*.json export, by SHA256
  external asm       every IL2CPP/BepInEx assembly the plugin csproj references

  python repo_manifest.py --write    # (re)generate baseline-manifest.json
  python repo_manifest.py --verify   # recompute and diff; non-zero on drift

ASCII-only stdout (this console is GBK). The JSON is written as UTF-8.

Why aggregated for the game trees: rlyehshoujotaix_cl_Data is 3.07 GB / 16k
files and is not evidence -- it is the game. Hashing it per file would turn a
2-second check into a minute for no verification value, so those trees get a
(count, bytes, newest-mtime) fingerprint and every tree that IS evidence
(exports, interop, BepInEx core, _review, _verify_*) is hashed per file.
"""
from __future__ import print_function
import argparse, concurrent.futures, hashlib, io, json, os, re, struct, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(HERE, "baseline-manifest.json")
EXPORTS = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter", "exports")
PLUGIN_DIR = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter")
CFG = os.path.join(ROOT, "BepInEx", "config", "dev.dpsmeter.cfg")
DLL = os.path.join(PLUGIN_DIR, "DpsMeter.dll")
RELEASE_DLL = os.path.join(HERE, "src", "bin", "Release", "DpsMeter.dll")

# Per-file hashed even though they are not committed: this is the "associate
# the excluded assets by hash" requirement, applied where a hash can actually
# catch a swap (binaries, the config, the corpus, evidence dumps).
HASHED_EXCLUDED_DIRS = ["BepInEx/interop", "BepInEx/core", "BepInEx/plugins/DpsMeter/masterdata",
                        "_dpsm_work/_review", "_dpsm_work/_verify_179", "_dpsm_work/_verify_178_live",
                        "_dpsm_work/enum_probe", "DpsMeter-0.9.0-r2"]
HASHED_EXCLUDED_FILES = ["GameAssembly.dll", "UnityPlayer.dll", "baselib.dll", "winhttp.dll",
                         "rlyehshoujotaix_cl.exe", "UnityCrashHandler64.exe",
                         "doorstop_config.ini", ".doorstop_version",
                         # NOT the plugin runtime log: BepInEx/config/dpsmeter_runtime.log is written
                         # continuously by the running game, so its hash is never stable and it is not a
                         # baseline asset. build() records its size as a live fingerprint instead.
                         "BepInEx/config/dev.dpsmeter.cfg.before-1.3.5-give-off"]
# Written continuously while the game runs: recorded so the baseline record includes them, but never
# hashed and never compared -- a hash would go red every few seconds during play.
LIVE_FILES = ["BepInEx/config/dpsmeter_runtime.log", "BepInEx/LogOutput.log"]
# Only counted + sized + newest-mtime: game/vendor payload, no verification value.
AGGREGATED_DIRS = ["rlyehshoujotaix_cl_Data", "D3D12", "dotnet", "汉化"]


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with io.open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def pe_net_sha256(path):
    """SHA-256 of a .NET PE/DLL after zeroing Roslyn deterministic stamp/GUID slots.

    Masks only: COFF TimeDateStamp (4B), DebugDirectory TimeDateStamps (4B each),
    CodeView RSDS GUID (16B), PdbChecksum payload (32B), and CLI #GUID Module MVID (16B).
    Leaves 100% of IL instructions, metadata tables, strings, and constants intact, so two
    builds of identical C# source against refreshed game interop DLLs still match exactly,
    while any 1-byte IL/metadata change flips the hash.
    """
    with io.open(path, "rb") as fh:
        b = bytearray(fh.read())
    if len(b) < 0x40 or b[:2] != b"MZ":
        return hashlib.sha256(b).hexdigest().upper(), 0
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if pe + 24 > len(b) or b[pe:pe + 4] != b"PE\x00\x00":
        return hashlib.sha256(b).hexdigest().upper(), 0
    n_sec = struct.unpack_from("<H", b, pe + 6)[0]
    opt_sz = struct.unpack_from("<H", b, pe + 20)[0]
    opt = pe + 24
    if opt + opt_sz > len(b):
        return hashlib.sha256(b).hexdigest().upper(), 0
    magic = struct.unpack_from("<H", b, opt)[0]
    dd_off = opt + (96 if magic == 0x10B else 112)
    sec_off = opt + opt_sz
    secs = []
    for i in range(n_sec):
        s = sec_off + i * 40
        if s + 40 > len(b):
            break
        vsz, va, rsz, raw = struct.unpack_from("<IIII", b, s + 8)
        secs.append((va, max(vsz, rsz), raw))

    def _rva2off(rva):
        for va, sz, raw in secs:
            if va <= rva < va + sz:
                return raw + (rva - va)
        return None

    masked = [0]

    def _zero(o, n):
        if o is not None and 0 <= o and n > 0 and o + n <= len(b):
            b[o:o + n] = b"\x00" * n
            masked[0] += n

    _zero(pe + 8, 4)  # COFF TimeDateStamp
    if dd_off + 15 * 8 <= opt + opt_sz:
        dbg_rva, dbg_sz = struct.unpack_from("<II", b, dd_off + 6 * 8)
        if dbg_rva and dbg_sz:
            doff = _rva2off(dbg_rva)
            if doff is not None:
                for i in range(dbg_sz // 28):
                    e = doff + i * 28
                    if e + 28 > len(b):
                        break
                    _zero(e + 4, 4)  # DebugDir TimeDateStamp
                    dtype, dsz, drva, draw = struct.unpack_from("<IIII", b, e + 12)
                    if dtype == 2 and draw and draw + 20 <= len(b) and b[draw:draw + 4] == b"RSDS":
                        _zero(draw + 4, 16)  # CodeView RSDS GUID
                    elif dtype == 19 and draw and dsz > 0 and draw + dsz <= len(b):
                        nul = b.find(b"\x00", draw, draw + dsz)
                        if nul >= 0:
                            _zero(nul + 1, (draw + dsz) - (nul + 1))  # PdbChecksum
        clr_rva, clr_sz = struct.unpack_from("<II", b, dd_off + 14 * 8)
        if clr_rva and clr_sz:
            coff = _rva2off(clr_rva)
            if coff is not None and coff + 16 <= len(b):
                md_rva, md_sz = struct.unpack_from("<II", b, coff + 8)
                md = _rva2off(md_rva)
                if md is not None and md + 16 <= len(b) and b[md:md + 4] == b"BSJB":
                    vlen = struct.unpack_from("<I", b, md + 12)[0]
                    p = md + 16 + vlen + 2
                    if p + 2 <= len(b):
                        n_str = struct.unpack_from("<H", b, p)[0]
                        p += 2
                        for _ in range(n_str):
                            if p + 8 > len(b):
                                break
                            so, ss = struct.unpack_from("<II", b, p)
                            p += 8
                            nul = b.find(b"\x00", p)
                            if nul < 0:
                                break
                            name = bytes(b[p:nul]).decode("ascii", "ignore")
                            p = (nul + 4) & ~3
                            if name == "#GUID" and ss >= 16:
                                _zero(md + so, 16)  # CLI Module MVID
    return hashlib.sha256(b).hexdigest().upper(), masked[0]


def check_dll_source_match(live_path=DLL, release_path=RELEASE_DLL):
    """Compare live deployed DLL against local Release build via masked IL+metadata net-SHA256."""
    if not os.path.isfile(live_path):
        return {"status": "missing_live"}
    live_raw = sha256_file(live_path)
    live_net, live_masked = pe_net_sha256(live_path)
    if not os.path.isfile(release_path):
        return {"status": "no_release_build", "liveRaw": live_raw, "liveNet": live_net, "maskedBytes": live_masked}
    rel_raw = sha256_file(release_path)
    rel_net, rel_masked = pe_net_sha256(release_path)
    return {
        "status": "ok" if live_net == rel_net else "mismatch",
        "liveRaw": live_raw,
        "releaseRaw": rel_raw,
        "rawMatch": (live_raw == rel_raw),
        "liveNet": live_net,
        "releaseNet": rel_net,
        "netMatch": (live_net == rel_net),
        "maskedBytes": live_masked,
        "liveBytes": os.path.getsize(live_path),
        "releaseBytes": os.path.getsize(release_path),
    }


def run_selftest():
    """Verify pe_net_sha256 ignores stamp/MVID bytes while catching any 1-byte IL tamper."""
    if not os.path.isfile(DLL):
        print("FAIL: live DLL missing for selftest")
        return 1
    orig = bytearray(io.open(DLL, "rb").read())
    with tempfile.TemporaryDirectory(prefix="dpsm_rm_st_") as td:
        p_orig = os.path.join(td, "orig.dll")
        p_stamp = os.path.join(td, "stamp.dll")
        p_il = os.path.join(td, "il.dll")
        io.open(p_orig, "wb").write(orig)
        # Flip PE COFF TimeDateStamp (stamp-only tamper -> netSha256 must remain EQUAL)
        pe = struct.unpack_from("<I", orig, 0x3C)[0]
        b_stamp = bytearray(orig)
        b_stamp[pe + 8] ^= 0xFF
        io.open(p_stamp, "wb").write(b_stamp)
        # Flip 1 byte inside .text IL payload (offset 0x3000 -> netSha256 must CHANGE)
        b_il = bytearray(orig)
        b_il[0x3000] ^= 0x01
        io.open(p_il, "wb").write(b_il)

        h_orig, m_orig = pe_net_sha256(p_orig)
        h_stamp, _ = pe_net_sha256(p_stamp)
        h_il, _ = pe_net_sha256(p_il)
        checks = [
            ("masked byte count > 0 (stamp/MVID/RSDS/PdbChecksum located)", m_orig >= 68),
            ("COFF TimeDateStamp flip preserves netSha256", h_orig == h_stamp),
            ("1-byte IL payload flip breaks netSha256", h_orig != h_il),
        ]
        failed = [n for n, ok in checks if not ok]
        for n, ok in checks:
            print("  [%s] %s" % ("PASS" if ok else "FAIL", n))
        print("repo_manifest selftest: %d/%d PASS" % (len(checks) - len(failed), len(checks)))
        return 0 if not failed else 1


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def git(*args):
    try:
        out = subprocess.check_output(["git"] + list(args), cwd=ROOT, stderr=subprocess.STDOUT)
        return out.decode("utf-8", "replace").strip()
    except Exception as ex:
        return None


def version_pair():
    bi = os.path.join(HERE, "src", "BuildInfo.cs")
    cs = os.path.join(HERE, "src", "DpsMeter.csproj")
    a = b = None
    if os.path.isfile(bi):
        m = re.search(r'Version\s*=\s*"([0-9.]+)"', io.open(bi, encoding="utf-8").read())
        a = m.group(1) if m else None
    if os.path.isfile(cs):
        m = re.search("<Version>([^<]+)</Version>", io.open(cs, encoding="utf-8").read())
        b = m.group(1) if m else None
    return {"buildinfo": a, "csproj": b, "agree": (a is not None and a == b)}


def rollback_anchor():
    """The newest DpsMeter.dll.<ver>.bak in the plugin dir: the version a rollback returns to."""
    best = None
    if os.path.isdir(PLUGIN_DIR):
        for fn in os.listdir(PLUGIN_DIR):
            m = re.match(r"DpsMeter\.dll\.([0-9][0-9.]*)\.bak$", fn)
            if not m:
                continue
            key = [int(x) for x in m.group(1).split(".") if x.isdigit()]
            if best is None or key > best[0]:
                best = (key, os.path.join(PLUGIN_DIR, fn))
    if not best:
        return None
    return {"path": rel(best[1]), "sha256": sha256_file(best[1]), "bytes": os.path.getsize(best[1])}


def config_record():
    if not os.path.isfile(CFG):
        return None
    switches = {}
    for line in io.open(CFG, encoding="utf-8", errors="replace").read().splitlines():
        m = re.match(r"\s*([A-Za-z0-9_]+)\s*=\s*(true|false)\s*$", line)
        if m:
            switches[m.group(1)] = m.group(2)
    return {"path": rel(CFG), "sha256": sha256_file(CFG), "bytes": os.path.getsize(CFG),
            "switches": switches}


def _hash_many(items, workers=8):
    """Hash [(key, abs_path), ...] concurrently; deterministic dict output."""
    if not items:
        return {}
    def _one(kv):
        k, p = kv
        return k, (sha256_file(p) if os.path.isfile(p) else None)
    if len(items) < 8 or workers <= 1:
        return dict(_one(kv) for kv in items)
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for k, h in pool.map(_one, items):
            out[k] = h
    return out


def corpus(exports_dir=None, workers=8):
    d = exports_dir or EXPORTS
    if not os.path.isdir(d):
        return []
    fns = [fn for fn in sorted(os.listdir(d)) if fn.startswith("battle_") and fn.endswith(".json")]
    def _one(fn):
        p = os.path.join(d, fn)
        head = io.open(p, "rb").read(4096).decode("utf-8", "replace")
        v = re.search(r'"version"\s*:\s*"([0-9.]+)"', head)
        q = re.search(r'"quest"\s*:\s*(\d+)', head)
        return {"file": fn, "bytes": os.path.getsize(p), "sha256": sha256_file(p),
                "version": v.group(1) if v else None, "quest": int(q.group(1)) if q else None}
    if len(fns) < 4 or workers <= 1:
        return [_one(fn) for fn in fns]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_one, fns))


def external_assemblies(workers=8):
    cs = os.path.join(HERE, "src", "DpsMeter.csproj")
    if not os.path.isfile(cs):
        return []
    t = io.open(cs, encoding="utf-8").read()
    cs_dir = os.path.dirname(cs)
    refs = re.findall(r"<Reference Include=\"([^\"]+)\">\s*<HintPath>([^<]+)</HintPath>", t)
    def _one(pair):
        name, hint = pair
        raw_p = hint.strip().replace("$(GameDir)", ROOT)
        p = raw_p if os.path.isabs(raw_p) else os.path.normpath(os.path.join(cs_dir, raw_p))
        rec = {"name": name, "path": rel(p)}
        if os.path.isfile(p):
            rec["sha256"] = sha256_file(p)
            rec["bytes"] = os.path.getsize(p)
        else:
            rec["sha256"] = None
            rec["missing"] = True
        return rec
    if len(refs) < 4 or workers <= 1:
        return [_one(pair) for pair in refs]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_one, refs))


def tracked_files(workers=8):
    files = git("ls-files")
    if not files:
        return None
    items = [(f, os.path.join(ROOT, f)) for f in files.splitlines()]
    return _hash_many(items, workers=workers)


def hashed_excluded(workers=8):
    items = []
    for d in HASHED_EXCLUDED_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for r, dirs, fns in os.walk(base):
            dirs[:] = [x for x in dirs if x not in ("bin", "obj", "__pycache__")]
            for fn in sorted(fns):
                p = os.path.join(r, fn)
                items.append((rel(p), p))
    for f in HASHED_EXCLUDED_FILES:
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            items.append((f, p))
    return _hash_many(items, workers=workers)


def _scan_dir_stats(base):
    n = 0
    b = 0
    newest = 0.0
    stack = [base]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            n += 1
                            b += st.st_size
                            if st.st_mtime > newest:
                                newest = st.st_mtime
                    except Exception:
                        continue
        except Exception:
            continue
    return {"files": n, "bytes": b, "newestMtime": int(newest)}


def aggregated(workers=4):
    dirs = [(d, os.path.join(ROOT, d)) for d in AGGREGATED_DIRS if os.path.isdir(os.path.join(ROOT, d))]
    if not dirs:
        return {}
    if workers <= 1 or len(dirs) <= 1:
        return {d: _scan_dir_stats(p) for d, p in dirs}
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(workers, len(dirs))) as pool:
        futs = {pool.submit(_scan_dir_stats, p): d for d, p in dirs}
        for fut, d in futs.items():
            out[d] = fut.result()
    return out


def build(exports_dir=None, workers=8):
    t0 = time.time()
    # Run the heavy I/O sections concurrently so full manifest build/verify drops from ~140s to ~15s.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_tracked = pool.submit(tracked_files, workers)
        f_excl = pool.submit(hashed_excluded, workers)
        f_corp = pool.submit(corpus, exports_dir, workers)
        f_agg = pool.submit(aggregated, 4)
        f_ext = pool.submit(external_assemblies, workers)
        git_head = git("rev-parse", "HEAD")
        ver = version_pair()
        dll_rec = ({"path": rel(DLL), "sha256": sha256_file(DLL),
                    "netSha256": pe_net_sha256(DLL)[0], "bytes": os.path.getsize(DLL)}
                   if os.path.isfile(DLL) else None)
        rb = rollback_anchor()
        cfg = config_record()
        tr = f_tracked.result()
        ex = f_excl.result()
        cp = f_corp.result()
        ag = f_agg.result()
        ext = f_ext.result()
    man = {"tool": "repo_manifest", "schema": "repo-baseline-1",
           "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "git": {"head": git_head, "tag": "baseline-1.7.11",
                   "trackedFiles": len(tr) if tr else 0},
           "version": ver,
           "deployed_dll": dll_rec,
           "rollback_anchor": rb,
           "config": cfg,
           "corpus": cp,
           "external_assemblies": ext,
           "tracked_sources": tr,
           "excluded_hashed": ex,
           "excluded_aggregate": ag,
           "live_fingerprint": dict((f, {"bytes": os.path.getsize(os.path.join(ROOT, f))})
                                    for f in LIVE_FILES
                                    if os.path.isfile(os.path.join(ROOT, f))),
           "seconds": round(time.time() - t0, 1)}
    return man


def diff_manifest(man, now):
    """Content drift, with one deliberate asymmetry: a file that did NOT exist at baseline time but does
    now is NOT drift. The baseline asserts "the things it recorded are unchanged", not "nothing new
    exists" -- the export directory is written by the running game and the repository is meant to grow
    with commits. A recorded file that VANISHED or CHANGED is drift. The batch-level input set is pinned
    separately, and exactly, by n0_acceptance.py input_freeze against a frozen snapshot.

    Returns (drift, grew, notes): notes are the game/vendor trees, whose size+mtime fingerprint moves
    whenever the game runs and therefore cannot be a baseline asset.
    """
    bad, grew, notes, changed = [], [], [], []
    # tracked_sources are SOURCE files: a refactor batch changes them on purpose, and their correctness is
    # judged by the behaviour suite and the acceptance run, not by a hash. So a changed source is reported
    # (for review) and a MISSING one is drift -- losing a file is the failure this check exists to catch.
    # The corpus is the opposite: a changed export file is corruption, so it stays drift.
    for key in ("version", "deployed_dll", "rollback_anchor", "config", "external_assemblies"):
        if man.get(key) != now.get(key):
            bad.append(key)
    for key in ("corpus", "tracked_sources", "excluded_hashed"):
        a = man.get(key) or {}
        b = now.get(key) or {}
        if isinstance(a, list):
            a = {e["file"]: e for e in a}
            b = {e["file"]: e for e in b}
        for k in sorted(set(list(a) + list(b))):
            if k not in a:
                grew.append("%s/%s" % (key, k))
            elif a.get(k) != b.get(k):
                (changed if key == "tracked_sources" else bad).append("%s/%s" % (key, k))
    a = man.get("excluded_aggregate") or {}
    b = now.get("excluded_aggregate") or {}
    for k in sorted(set(list(a) + list(b))):
        if a.get(k) != b.get(k):
            notes.append("excluded_aggregate/%s" % k)
    return bad, grew, notes, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--check-dll", action="store_true",
                    help="Compare live DpsMeter.dll against local Release build via IL+metadata net-SHA256")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--exports", default=None,
                    help="export directory the corpus list describes (default: the live one)")
    a = ap.parse_args()
    if a.selftest:
        return run_selftest()
    if a.check_dll:
        ver = version_pair()
        chk = check_dll_source_match()
        print("version    : %s (agree=%s)" % (ver["buildinfo"], ver["agree"]))
        print("dll_status : %s (masked=%s B)" % (chk.get("status"), chk.get("maskedBytes")))
        if chk.get("liveRaw"):
            print("  live raw : %s (%s B)" % (chk["liveRaw"], chk.get("liveBytes", "")))
            print("  live net : %s" % chk["liveNet"])
        if chk.get("releaseRaw"):
            print("  bin  raw : %s (%s B, raw_match=%s)" % (chk["releaseRaw"], chk.get("releaseBytes", ""), chk.get("rawMatch")))
            print("  bin  net : %s (net_match=%s)" % (chk["releaseNet"], chk.get("netMatch")))
        if chk.get("status") == "mismatch" or not ver["agree"]:
            return 1
        return 0
    if a.verify:
        if not os.path.isfile(a.out):
            print("BLOCK: no manifest at %s (run --write first)" % a.out)
            return 1
        man = json.load(io.open(a.out, encoding="utf-8"))
        now = build(a.exports)
        bad, grew, note, changed = diff_manifest(man, now)
        dll_chk = check_dll_source_match()
        if dll_chk.get("status") == "mismatch":
            bad.append("deployed_dll_vs_release_build_net_sha256")
        print("verify: tracked=%s hashed_excluded=%s corpus=%s" %
              (len(now.get("tracked_sources") or {}), len(now.get("excluded_hashed") or {}),
               len(now.get("corpus") or [])))
        if dll_chk.get("status") == "ok":
            print("dll_source_match: OK (netSha256=%s, raw_match=%s, masked=%dB)" %
                  (dll_chk["liveNet"][:16], dll_chk["rawMatch"], dll_chk["maskedBytes"]))
        elif dll_chk.get("status") == "no_release_build":
            print("dll_source_match: SKIP (no local Release build at _dpsm_work/src/bin/Release/DpsMeter.dll)")
        for k in bad[:40]:
            print("DRIFT: %s" % k)
        for k in grew[:10]:
            print("GREW (new since the baseline; not drift): %s" % k)
        for k in note[:10]:
            print("NOTE (game/vendor tree moved; its fingerprint is informational): %s" % k)
        for k in changed[:40]:
            print("CHANGED (source file this batch works on; review, not drift): %s" % k)
        print("manifest verify: drift=%d changed=%d grew=%d notes=%d"
              % (len(bad), len(changed), len(grew), len(note)))
        return 1 if bad else 0
    # The SAME export directory --write and --verify are given, or the two disagree the moment the
    # running game adds a battle (that mistake was caught by --verify on the first attempt).
    man = build(a.exports)
    io.open(a.out, "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True))
    print("wrote %s (%d bytes, %.1fs)" % (a.out, os.path.getsize(a.out), man["seconds"]))
    print("  version    : %s (agree=%s)" % (man["version"]["buildinfo"], man["version"]["agree"]))
    print("  dll        : %s" % (man["deployed_dll"] or {}).get("sha256"))
    print("  dll_net    : %s" % (man["deployed_dll"] or {}).get("netSha256"))
    print("  rollback   : %s" % (man["rollback_anchor"] or {}).get("path"))
    print("  tracked    : %d files hashed" % len(man["tracked_sources"] or {}))
    print("  corpus     : %d exports" % len(man["corpus"]))
    print("  excluded   : %d files hashed, %d dirs aggregated" %
          (len(man["excluded_hashed"]), len(man["excluded_aggregate"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
