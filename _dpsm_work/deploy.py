# -*- coding: utf-8 -*-
"""Safe deployment helper for DpsMeter (enforces AGENTS.md section 5).

What it does:
  1. Verifies the game process (rlyehshoujotaix_cl.exe) is NOT running and the target DLL is not locked;
  2. Hashes the two protected crash anchors (DpsMeter-1.0.48-crash.bak / DpsMeter-1.0.49-crash.bak) before;
  3. Backs up ONLY DpsMeter.dll and dev.dpsmeter.cfg (NEVER exports/ or extract/, avoiding multi-GB copies);
  4. Replaces BepInEx/plugins/DpsMeter/DpsMeter.dll from _dpsm_work/src/bin/Release/DpsMeter.dll;
  5. Re-hashes the deployed DLL and both crash anchors after replacement and prints an ASCII summary.

Usage:
  python _dpsm_work/deploy.py --dry-run [--tag NAME]
  python _dpsm_work/deploy.py --tag r115
  python _dpsm_work/deploy.py --selftest
ASCII-only stdout (GBK console). Exit: 0 ok / 1 blocked or error.
"""
from __future__ import print_function
import argparse, hashlib, io, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC_DLL = os.path.join(HERE, "src", "bin", "Release", "DpsMeter.dll")
PLUGIN_DIR = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter")
LIVE_DLL = os.path.join(PLUGIN_DIR, "DpsMeter.dll")
LIVE_CFG = os.path.join(ROOT, "BepInEx", "config", "dev.dpsmeter.cfg")
BACKUP_ROOT = os.path.join(HERE, "deploy-backup")
CRASH_ANCHORS = ("DpsMeter-1.0.48-crash.bak", "DpsMeter-1.0.49-crash.bak")
GAME_EXE = "rlyehshoujotaix_cl.exe"


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with io.open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def _iter_process_names_win32():
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        MAX_PATH = 260

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * MAX_PATH),
            ]

        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.Process32FirstW.restype = wintypes.BOOL
        k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32NextW.restype = wintypes.BOOL
        k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.CloseHandle.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return None
        names = []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            if k32.Process32FirstW(snap, ctypes.byref(entry)):
                while True:
                    names.append(entry.szExeFile)
                    if not k32.Process32NextW(snap, ctypes.byref(entry)):
                        break
        finally:
            k32.CloseHandle(snap)
        return names
    except Exception:
        return None


def is_process_running(exe_name):
    target = (exe_name or "").lower()
    if not target:
        return False
    names = _iter_process_names_win32()
    if names is not None:
        return any(n.lower() == target for n in names)
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq %s" % exe_name, "/NH"],
            stderr=subprocess.STDOUT,
            timeout=5,
        ).decode("ascii", "replace")
        return target in out.lower()
    except Exception:
        return False


def is_game_running():
    return is_process_running(GAME_EXE)


def is_file_locked(path):
    if not os.path.isfile(path):
        return False
    try:
        with io.open(path, "r+b"):
            return False
    except OSError:
        return True


def hash_anchors(plugin_dir):
    out = {}
    for name in CRASH_ANCHORS:
        p = os.path.join(plugin_dir, name)
        out[name] = sha256_file(p) if os.path.isfile(p) else None
    return out


def deploy(src_dll, plugin_dir, live_cfg, backup_root, tag, dry_run=False, check_proc=True):
    live_dll = os.path.join(plugin_dir, "DpsMeter.dll")
    if not os.path.isfile(src_dll):
        return 1, {"error": "built DLL missing: " + src_dll}
    if check_proc and is_game_running():
        return 1, {"error": "game process %s is running; close game first" % GAME_EXE}
    if is_file_locked(live_dll):
        return 1, {"error": "target DLL is locked: " + live_dll}

    before_sha = sha256_file(live_dll) if os.path.isfile(live_dll) else None
    before_bytes = os.path.getsize(live_dll) if os.path.isfile(live_dll) else 0
    new_sha = sha256_file(src_dll)
    new_bytes = os.path.getsize(src_dll)
    anchors_before = hash_anchors(plugin_dir)

    bname = "pre-%s-%s" % (tag or time.strftime("%Y%m%d_%H%M%S"), (before_sha or "NONE")[:8])
    backup_dir = os.path.join(backup_root, bname)
    info = {
        "dryRun": bool(dry_run),
        "beforeSha256": before_sha,
        "beforeBytes": before_bytes,
        "afterSha256": new_sha,
        "afterBytes": new_bytes,
        "backupDir": backup_dir,
        "anchorsBefore": anchors_before,
        "anchorsAfter": None,
        "changed": before_sha != new_sha,
    }
    if dry_run:
        return 0, info

    os.makedirs(backup_dir, exist_ok=True)
    if os.path.isfile(live_dll):
        shutil.copy2(live_dll, os.path.join(backup_dir, "DpsMeter.dll"))
    if live_cfg and os.path.isfile(live_cfg):
        shutil.copy2(live_cfg, os.path.join(backup_dir, "dev.dpsmeter.cfg"))

    shutil.copy2(src_dll, live_dll)
    deployed_sha = sha256_file(live_dll)
    anchors_after = hash_anchors(plugin_dir)
    info["afterSha256"] = deployed_sha
    info["afterBytes"] = os.path.getsize(live_dll)
    info["anchorsAfter"] = anchors_after
    if deployed_sha != new_sha:
        return 1, dict(info, error="post-copy sha256 mismatch")
    if anchors_after != anchors_before:
        return 1, dict(info, error="crash anchor hash changed during deploy")
    return 0, info


def selftest():
    tmp = tempfile.mkdtemp(prefix="dpsm_deploy_selftest_")
    bad = 0
    try:
        pdir = os.path.join(tmp, "plugin")
        bdir = os.path.join(tmp, "backups")
        os.makedirs(os.path.join(pdir, "exports"))
        src = os.path.join(tmp, "new_DpsMeter.dll")
        live = os.path.join(pdir, "DpsMeter.dll")
        cfg = os.path.join(tmp, "dev.dpsmeter.cfg")
        io.open(live, "wb").write(b"old-dll-bytes")
        io.open(src, "wb").write(b"new-dll-bytes-v2")
        io.open(cfg, "wb").write(b"[General]\nOverlayMode = ugui\n")
        io.open(os.path.join(pdir, "exports", "battle_big.json"), "wb").write(b"X" * 4096)
        for a in CRASH_ANCHORS:
            io.open(os.path.join(pdir, a), "wb").write(("anchor-" + a).encode("ascii"))

        # 1. dry-run makes no backup and does not overwrite live DLL
        rc, info = deploy(src, pdir, cfg, bdir, "st", dry_run=True, check_proc=False)
        ok1 = (rc == 0 and not os.path.exists(info["backupDir"]) and sha256_file(live) == info["beforeSha256"])
        print("  [%s] dry-run leaves live DLL and backups untouched" % ("PASS" if ok1 else "FAIL"))
        if not ok1:
            bad += 1

        # 2. real deploy copies DLL, backs up ONLY DLL+cfg (never exports/), preserves crash anchors
        rc, info = deploy(src, pdir, cfg, bdir, "st", dry_run=False, check_proc=False)
        bak_files = sorted(os.listdir(info["backupDir"])) if os.path.isdir(info["backupDir"]) else []
        ok2 = (rc == 0 and sha256_file(live) == sha256_file(src)
               and bak_files == ["DpsMeter.dll", "dev.dpsmeter.cfg"]
               and info["anchorsBefore"] == info["anchorsAfter"])
        print("  [%s] deploy swaps DLL, excludes exports/ from backup, preserves crash anchors" % ("PASS" if ok2 else "FAIL"))
        if not ok2:
            bad += 1

        # 3. missing source DLL is rejected
        rc, _ = deploy(os.path.join(tmp, "nope.dll"), pdir, cfg, bdir, "st2", dry_run=False, check_proc=False)
        ok3 = (rc == 1)
        print("  [%s] missing built DLL returns exit 1" % ("PASS" if ok3 else "FAIL"))
        if not ok3:
            bad += 1

        # 4. fast Win32 Toolhelp32 process check detects current python.exe and rejects bogus exe
        cur_exe = os.path.basename(sys.executable)
        t0 = time.time()
        ok4 = (is_process_running(cur_exe) and not is_process_running("__dpsm_nonexistent_proc_9999__.exe"))
        dt_ms = int((time.time() - t0) * 1000)
        print("  [%s] Win32 Toolhelp32 process check (%d ms)" % ("PASS" if ok4 else "FAIL", dt_ms))
        if not ok4:
            bad += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("deploy selftest: 4 case(s), %d failed" % bad)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="Safe DpsMeter DLL deployment helper")
    ap.add_argument("--tag", default="", help="backup tag (e.g. r115)")
    ap.add_argument("--dry-run", action="store_true", help="verify and print plan without writing")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument("--selftest", action="store_true", help="run isolated temp selftest")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    rc, info = deploy(SRC_DLL, PLUGIN_DIR, LIVE_CFG, BACKUP_ROOT, a.tag, dry_run=a.dry_run)
    if a.json:
        print(json.dumps(info, ensure_ascii=True, indent=2, sort_keys=True))
    else:
        if rc != 0:
            print("DEPLOY BLOCKED: %s" % info.get("error", "unknown"))
        else:
            mode = "DRY-RUN" if a.dry_run else "DEPLOYED"
            print("%s: %s (%d B) -> %s (%d B)" % (
                mode, (info["beforeSha256"] or "-")[:12], info["beforeBytes"],
                (info["afterSha256"] or "-")[:12], info["afterBytes"]))
            print("  backup : %s" % info["backupDir"])
            for k, v in sorted((info["anchorsAfter"] or info["anchorsBefore"] or {}).items()):
                print("  anchor : %s = %s" % (k, (v or "MISSING")[:12]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
