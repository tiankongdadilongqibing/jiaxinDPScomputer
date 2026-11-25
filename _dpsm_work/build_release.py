# -*- coding: utf-8 -*-
"""Release packaging tool for DpsMeter.

Builds Release DpsMeter.dll (0 warnings/errors), verifies BuildInfo.cs vs DpsMeter.csproj version
agreement, optionally runs BehaviorTests, and emits a clean zip archive with SHA256SUMS.txt and a
lightweight player-default config template (diagnostic probes disabled by default).

Usage:
  python _dpsm_work/build_release.py [--out-dir DIR] [--skip-tests] [--include-full]
  python _dpsm_work/build_release.py --selftest
ASCII-only stdout (GBK console). Exit: 0 ok / 1 error.
"""
from __future__ import print_function
import argparse, hashlib, io, os, re, shutil, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC_DIR = os.path.join(HERE, "src")
CSPROJ = os.path.join(SRC_DIR, "DpsMeter.csproj")
BUILD_INFO = os.path.join(SRC_DIR, "BuildInfo.cs")
BUILT_DLL = os.path.join(SRC_DIR, "bin", "Release", "DpsMeter.dll")
TESTS_PROJ = os.path.join(HERE, "tests", "BehaviorTests", "BehaviorTests.csproj")
INSTALL_DOC = os.path.join(ROOT, "安装说明.txt")
USAGE_DOC = os.path.join(ROOT, "DpsMeter-使用说明-完整版.txt")
PLAYER_CFG_TEMPLATE = os.path.join(HERE, "dev.dpsmeter.player.cfg")


def _find_dotnet():
    cands = [os.environ.get("DPSM_DOTNET"), r"D:\dmmplayer\dotnet-sdk6\dotnet.exe", shutil.which("dotnet")]
    for c in cands:
        if c and os.path.isfile(c) and os.path.isdir(os.path.join(os.path.dirname(c), "sdk")):
            return c
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return r"D:\dmmplayer\dotnet-sdk6\dotnet.exe"


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with io.open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def read_versions(build_info=BUILD_INFO, csproj=CSPROJ):
    m1 = re.search(r'Version\s*=\s*"([0-9.]+)"', io.open(build_info, encoding="utf-8").read())
    m2 = re.search(r"<Version>([^<]+)</Version>", io.open(csproj, encoding="utf-8").read())
    return (m1.group(1) if m1 else None, m2.group(1) if m2 else None)


def pack_update_zip(version, dll_path, out_dir, extra_files=None):
    os.makedirs(out_dir, exist_ok=True)
    zip_name = "DpsMeter-v%s.zip" % version
    zip_path = os.path.join(out_dir, zip_name)
    entries = [("BepInEx/plugins/DpsMeter/DpsMeter.dll", dll_path)]
    for arc, real in (extra_files or []):
        if real and os.path.isfile(real):
            entries.append((arc, real))
    sums = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arc, real in entries:
            zf.write(real, arc)
            sums.append("%s  %s" % (sha256_file(real), arc))
        zf.writestr("SHA256SUMS.txt", "\n".join(sums) + "\n")
    return zip_path, sha256_file(zip_path), len(entries) + 1


def selftest():
    tmp = tempfile.mkdtemp(prefix="dpsm_release_selftest_")
    bad = 0
    try:
        dll = os.path.join(tmp, "DpsMeter.dll")
        doc = os.path.join(tmp, "install.txt")
        io.open(dll, "wb").write(b"fake-release-dll")
        io.open(doc, "w", encoding="utf-8").write("install notes\n")
        zp, zsha, cnt = pack_update_zip("9.9.9", dll, os.path.join(tmp, "out"),
                                        [("install.txt", doc)])
        with zipfile.ZipFile(zp, "r") as zf:
            names = sorted(zf.namelist())
            sums = zf.read("SHA256SUMS.txt").decode("utf-8")
        ok1 = (os.path.isfile(zp) and cnt == 3
               and "BepInEx/plugins/DpsMeter/DpsMeter.dll" in names
               and "SHA256SUMS.txt" in names
               and sha256_file(dll) in sums)
        print("  [%s] pack_update_zip writes DLL + docs + matching SHA256SUMS" % ("PASS" if ok1 else "FAIL"))
        if not ok1:
            bad += 1

        v1, v2 = read_versions()
        ok2 = (v1 is not None and v1 == v2)
        print("  [%s] BuildInfo.cs (%s) matches DpsMeter.csproj (%s)" % ("PASS" if ok2 else "FAIL", v1, v2))
        if not ok2:
            bad += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("build_release selftest: 2 case(s), %d failed" % bad)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="Build and package a DpsMeter release zip")
    ap.add_argument("--out-dir", default=os.path.join(HERE, "releases"),
                    help="output directory for release zips (default: _dpsm_work/releases)")
    ap.add_argument("--skip-build", action="store_true", help="reuse existing bin/Release/DpsMeter.dll")
    ap.add_argument("--skip-tests", action="store_true", help="skip BehaviorTests")
    ap.add_argument("--selftest", action="store_true", help="run isolated temp selftest")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    v_bi, v_cs = read_versions()
    if not v_bi or v_bi != v_cs:
        print("BLOCK: version mismatch BuildInfo=%s vs csproj=%s" % (v_bi, v_cs))
        return 1

    dotnet = _find_dotnet()
    if not a.skip_build:
        rc = subprocess.call([dotnet, "build", CSPROJ, "-c", "Release", "-v", "minimal"])
        if rc != 0:
            print("BLOCK: Release build failed (rc=%d)" % rc)
            return 1
    if not a.skip_tests:
        rc = subprocess.call([dotnet, "run", "--project", TESTS_PROJ, "-c", "Release", "--", "--quiet"])
        if rc != 0:
            print("BLOCK: BehaviorTests failed (rc=%d)" % rc)
            return 1
    if not os.path.isfile(BUILT_DLL):
        print("BLOCK: missing DLL at " + BUILT_DLL)
        return 1

    extras = [
        ("INSTALL.txt", INSTALL_DOC),
        ("USAGE.txt", USAGE_DOC),
        ("BepInEx/config/dev.dpsmeter.player.cfg.example", PLAYER_CFG_TEMPLATE),
    ]
    zp, zsha, cnt = pack_update_zip(v_bi, BUILT_DLL, a.out_dir, extras)
    print("RELEASE PACKAGED: %s" % zp)
    print("  version : %s" % v_bi)
    print("  entries : %d" % cnt)
    print("  bytes   : %d" % os.path.getsize(zp))
    print("  sha256  : %s" % zsha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
