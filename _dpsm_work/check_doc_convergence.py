# -*- coding: utf-8 -*-
"""P1-B acceptance guard: the five main documents must not contradict the repository.

NEXT-STEPS.md P1-B acceptance is a CROSS-DOCUMENT spot check: "pick the deployed version, schema version,
export count, 411001/700817/9999 applicability, attackPower status and knownLimits out of the five main
documents and they must agree". Reading them once satisfies that once; this script makes it a command.
It is the P1-B analogue of what P0-A did for the validators: a claim nobody can re-check is not a claim.

THE SOURCES OF TRUTH ARE THE REPOSITORY, NOT THIS FILE:
  version       <- src/BuildInfo.cs
  sha256        <- the DEPLOYED BepInEx/plugins/DpsMeter/DpsMeter.dll (hashed here)
  schema        <- src/Output/Contribution.cs (the literal the plugin writes)
  export count  <- the exports directory
  applicability <- contribution_applicability_report.json (the P0-D scanner output)
  knownLimits   <- src/Output/Contribution.cs vs contrib/report_json.py

RULES (each is a way the documents contradicted the repo before this round):
  R1 each document names the CURRENT version somewhere;
  R2 no document claims an OLDER version is current/deployed/newest. The version must FOLLOW the claim
     verb, so "1.7.6 latest BATTLE" is not a version claim; historical lines are exempt and a line counts
     as historical only if it says so (history/back-then/report-time/dispatch/previously/rollback/...);
  R3 the status documents carry the CURRENT deployed SHA256 prefix;
  R4 nothing still calls the contribution schema 0.1-draft outside a historical line, and the documents
     that state the schema state the current one;
  R5 a CORPUS-TOTAL claim (total marker + N + files, on a line that names the quest breakdown) must be
     the current count; the status documents must carry the current count. Subset counts such as "all 13
     files that carry the section" are not corpus totals and are not flagged;
  R6 the training ground is not_comparable and no document claims it comparable;
  R7 no live document claims the attack-power addends are unsplit;
  R8 the knownLimits list is IDENTICAL in the plugin and the offline core (parsed as JSON, so a parser
     that matches nothing cannot silently pass), and it has the expected 6 items.

Usage: python check_doc_convergence.py [--selftest]   (ASCII output; exit 0 = converged, 1 = not)
"""
from __future__ import print_function
import argparse, glob, hashlib, io, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

# R12 (RF8b): artifacts whose EXISTENCE falsifies a "not done" sentence. Keep the phrases negative AND
# distinctive; whitespace is normalised before matching. Motivated by the round-21 status pass (RF8A).
STATUS_ARTIFACTS = [
    ("src/Ui/DisplayFormat.cs", ["DisplayFormat\u672a\u62bd\u51fa", "\u6d4b\u91cf\u622a\u65ad\u672a\u505a"]),
    ("src/Policy/CompositionTolerancePolicy.cs", ["\u94fe\u81ea\u8eab\u7a97\u53e3\u4ecd\u672a\u505a",
                                                 "\u5bb9\u5dee\u4ecd\u662f\u88f8\u5b57\u9762\u91cf"]),
    ("src/Ui/ContributionRowModel.cs", ["RowViewModel\u672a\u505a", "\u884c\u6570\u636e\u6a21\u578b\u672a\u505a"]),
    ("src/Runtime/AttackSnapshot.cs", ["\u653b\u51fb\u5feb\u7167\u672a\u8fc1\u79fb"]),
]
ROOT = os.path.abspath(os.path.join(HERE, ".."))
EXPORTS = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter", "exports")
LIVE_DLL = os.path.join(ROOT, "BepInEx", "plugins", "DpsMeter", "DpsMeter.dll")
CONTRIB_CS = os.path.join(HERE, "src", "Output", "Contribution.cs")
REPORT_JSON = os.path.join(HERE, "contrib", "report_json.py")

DOCS = [
    ("dictionary", os.path.join(HERE, "CONTRIBUTION-DATA-DICTIONARY.md")),
    ("report", os.path.join(HERE, "CONTRIBUTION-TABLE-REPORT.md")),
    ("plan", os.path.join(HERE, "PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN.md")),
    ("handoff", os.path.join(HERE, "HANDOFF.md")),
    ("index", os.path.join(ROOT, "DpsMeter-\u6587\u6863\u7d22\u5f15.md")),
    # RF0: PROJECT-STATUS.md answers "what is true NOW", so a contradiction in it is the worst kind.
    # It was outside this guard until the plan (section 2) pointed at three wrong numbers inside it.
    ("status", os.path.join(HERE, "PROJECT-STATUS.md")),
]
STATUS_DOCS = ("index", "handoff", "status")
APPLICABILITY = os.path.join(HERE, "contribution_applicability_report.json")

HIST = ["\u5386\u53f2", "\u5f53\u65f6", "\u62a5\u544a\u751f\u6210\u65f6", "\u62a5\u544a\u65f6",
        "\u6d3e\u53d1", "\u6b64\u524d", "\u66fe\u7ecf", "\u65f6\u70b9", "\u57fa\u7ebf", "\u524d\u4e00\u7248",
        "\u56de\u9000", "\u5907\u4efd", "\u4f5c\u5e9f", "\u64a4\u56de", "~~", "\u5df2\u6536\u655b",
        "\u65e7", "\u5f52\u6863", "\u9a8c\u6536", "\u5f53\u65f6\u7684"]
# claim verbs about a DEPLOYED VERSION (not "latest battle")
M_OLD_DEPLOY = ["\u5f53\u524d\u90e8\u7f72", "\u5df2\u90e8\u7f72", "\u90e8\u7f72\u4e2d", "\u6700\u65b0\u7248", "\u6700\u65b0\u4e00\u7248"]
M_UNSPLIT = ["\u672a\u62c6", "\u5c1a\u672a\u5b8c\u5168\u62c6\u5206", "\u5c1a\u672a\u5b9e\u73b0"]
M_COUNT = ["\u5171", "\u7d2f\u8ba1", "\u603b\u8ba1", "\u5f53\u524d"]
M_DRAFT = "0.1-draft"
M_EXPECTED_LIMITS = 6


def read(path):
    with io.open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def lines_of(text):
    return text.split("\n")


def is_historical(line):
    return any(m in line for m in HIST)


def version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def known_limits(cs_text, py_text):
    """(csharp list, python list). The C# writes the array inside a JSON string literal, so the segment
    reads [\"a\",\"b\"]; the Python file writes a plain array. Unescape + json.loads is exact, whereas a
    regex over escaped quotes silently matched NOTHING -- a guard that checks nothing is the failure mode
    this whole round is about."""
    def grab(text, key):
        i = text.find(key)
        if i < 0:
            return None
        j = text.find("[", i)
        if j < 0:
            return None
        depth = 0
        for k in range(j, len(text)):
            if text[k] == "[":
                depth += 1
            elif text[k] == "]":
                depth -= 1
                if depth == 0:
                    return text[j:k + 1]
        return None
    def parse(seg):
        if not seg:
            return None
        s = seg.replace(chr(92) + chr(34), chr(34))          # C# writes [\"a\",\"b\"]
        s = re.sub(r",\s*\]$", "]", s)                      # Python allows a trailing comma; JSON does not
        try:
            return json.loads(s)
        except ValueError:
            return None
    return parse(grab(cs_text, "knownLimits")), parse(grab(py_text, "knownLimits"))


def export_facts(exports_dir=None):
    """version -> [files that CARRY the contribution section, total files of that version].

    R10 needs this because the documents state a version DISTRIBUTION, and the old guard only counted
    files: a line that called 1.6.0 a "pre-section version" sat next to a 1.6.0 file that carries the
    section, and nothing noticed. Read-only, and the tail is read because the section is the last key.
    """
    out = {}
    for p in glob.glob(os.path.join(exports_dir or EXPORTS, "battle_*.json")):
        size = os.path.getsize(p)
        head = io.open(p, "rb").read(4096).decode("utf-8", "replace")
        m = re.search(r'"version"\s*:\s*"([0-9.]+)"', head)
        v = m.group(1) if m else "?"
        with io.open(p, "rb") as fh:
            fh.seek(max(0, size - 400000))
            tail = fh.read().decode("utf-8", "replace")
        rec = out.setdefault(v, [0, 0])
        rec[1] += 1
        if '"contribution":{' in tail:
            rec[0] += 1
    return out


def acceptance_facts():
    """The NEWEST acceptance_*/ archive: the record of the pipeline's command and check counts.

    The documents state a property of the TOOL, and an archive is where that property is written down.
    During a batch the newest archive is still the previous batch's, which is exactly what makes R9
    non-circular: a run cannot be judged against counts it has not written yet. The workflow is
    "run the batch -> update the stated counts from the new archive -> re-run THIS guard alone"."""
    best = None
    for d in glob.glob(os.path.join(HERE, "acceptance_*")):
        rj = os.path.join(d, "runs.json")
        cj = os.path.join(d, "corpus_manifest.json")
        if not (os.path.isfile(rj) and os.path.isfile(cj)):
            continue
        mt = os.path.getmtime(rj)
        if best is None or mt > best[0]:
            best = (mt, d)
    if not best:
        return None
    runs = json.loads(read(os.path.join(best[1], "runs.json"))).get("runs") or []
    checks = json.loads(read(os.path.join(best[1], "corpus_manifest.json"))).get("checks") or []
    return {"dir": os.path.basename(best[1]), "runs": len(runs), "checks": len(checks)}


def load_truth(app_path=None, exports_dir=None):
    b = read(os.path.join(HERE, "src", "BuildInfo.cs"))
    m = re.search(r'Version\s*=\s*"([0-9][0-9.]*)"', b)
    version = m.group(1) if m else None
    c = read(CONTRIB_CS)
    m = re.search(r'schemaVersion\\?":\\?"([0-9][0-9.]*)', c)
    schema = m.group(1) if m else None
    sha = None
    if os.path.isfile(LIVE_DLL):
        with open(LIVE_DLL, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest().upper()
    app = {}
    # RF0 output isolation: this used to read a FIXED path that the acceptance batch does not refresh,
    # so R6 could be satisfied by a stale scan. --applicability points it at the batch's own file.
    rp = app_path or APPLICABILITY
    if os.path.isfile(rp):
        for e in json.loads(read(rp)).get("exports", []):
            app.setdefault(str(e.get("quest")), set()).add(e.get("modelApplicability"))
    app = dict((k, sorted(v)) for k, v in app.items())
    exp_dir = exports_dir or EXPORTS
    is_live_exports = os.path.abspath(exp_dir) == os.path.abspath(EXPORTS)
    return {"version": version, "schema": schema, "sha": sha,
            "exports": len(glob.glob(os.path.join(exp_dir, "battle_*.json"))),
            "exportsDir": os.path.relpath(exp_dir, ROOT).replace(os.sep, "/"),
            "isLiveExports": is_live_exports,
            "applicability": app, "applicabilitySource": os.path.relpath(rp, ROOT).replace(os.sep, "/"),
            "sectionVersions": export_facts(exports_dir), "acceptance": acceptance_facts(),
            "knownLimits": known_limits(c, read(REPORT_JSON))}


def audit(docs, truth):
    """docs: {name: text}. Returns [(rule, ok, detail)]. Pure, so --selftest can feed tampered text."""
    out = []
    def add(rule, ok, detail):
        out.append((rule, bool(ok), detail))
    ver = truth["version"]
    # R1
    miss = [n for n, t in docs.items() if ver not in t]
    add("R1 every document names the current version %s" % ver, not miss, "missing in: %s" % miss)
    # R2: the version must follow the claim verb
    bad = []
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            if is_historical(l):
                continue
            for word in M_OLD_DEPLOY:
                for wm in re.finditer(re.escape(word), l):
                    tail = l[wm.end():wm.end() + 14]
                    m = re.search(r"([0-9]+\.[0-9]+\.[0-9]+)", tail)
                    if m and version_tuple(m.group(1)) < version_tuple(ver):
                        bad.append("%s:%d: %s %s" % (n, i + 1, word, m.group(1)))
    add("R2 no document calls an older version current/deployed/newest", not bad, "; ".join(bad[:4]))
    # R3
    pref = (truth["sha"] or "")[:8]
    miss = [n for n in STATUS_DOCS if pref and pref not in docs.get(n, "")]
    add("R3 status documents carry the deployed SHA256 prefix %s" % pref, not miss, "missing in: %s" % miss)
    # R4
    bad = []
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            if M_DRAFT in l and not is_historical(l):
                bad.append("%s:%d" % (n, i + 1))
    staters = [n for n, t in docs.items() if "schemaVersion" in t]
    miss = [n for n in staters if truth["schema"] not in docs[n]]
    add("R4 schema is %s wherever it is stated (0.1-draft only on historical lines)" % truth["schema"],
        not bad and not miss, "stale=%s missing=%s" % (bad[:3], miss))
    # R5: corpus totals only (a line that names the quest breakdown).
    # On frozen snapshots (e.g. rf0), STATUS_DOCS must state the exact snapshot count.
    # On the live-growing exports/ directory, live totals are owned by STATUS-SNAPSHOT.json
    # (status_snapshot.py) so playing a new battle never turns hand-written Markdown red;
    # stale/contradictory corpus-total claims in any doc still fail.
    bad = []
    pat = "(?:%s)\\s*<?\\**\\s*([0-9]+)\\s*\\u4efd" % "|".join(M_COUNT)
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            if "411001" not in l:
                continue
            for m in re.finditer(pat, l):
                if int(m.group(1)) != truth["exports"] and not is_historical(l):
                    bad.append("%s:%d says %s" % (n, i + 1, m.group(0)))
    cur = str(truth["exports"])
    miss = (
        []
        if truth.get("isLiveExports")
        else [n for n in STATUS_DOCS if not re.search(cur + r"\s*\u4efd", docs.get(n, ""))]
    )
    add("R5 a corpus total (with the quest breakdown) is %s everywhere it is stated" % cur,
        not bad and not miss, "stale=%s missing=%s" % (bad[:4], miss))
    # R6
    bad = []
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            if "9999" in l and "not_comparable" not in l and re.search(r"full|\u53ef\u4f5c\u57fa\u51c6", l):
                bad.append("%s:%d" % (n, i + 1))
    want = truth["applicability"].get("9999")
    add("R6 the training ground is not_comparable and no document claims it comparable",
        not bad and want == ["not_comparable"],
        "offenders=%s applicability[9999]=%s" % (bad[:3], want))
    # R7
    bad = []
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            if is_historical(l):
                continue
            if any(w in l for w in M_UNSPLIT) and ("attackPower" in l or "\u52a0\u7b97" in l):
                bad.append("%s:%d" % (n, i + 1))
    add("R7 no live document claims the attack-power addends are unsplit", not bad, "offenders=%s" % bad[:4])
    # R8
    cs, py = truth["knownLimits"]
    same = bool(cs) and cs == py and len(cs) == M_EXPECTED_LIMITS
    add("R8 plugin and offline knownLimits are the same %d strings" % (len(cs) if cs else 0), same,
        "cs=%s py=%s" % (len(cs) if cs else None, len(py) if py else None))
    # R9: the stated command/check counts. The plan (section 5.6) named this gap: the guard compared
    # WORDS, so a document could say "29 commands / 50 checks" while the pipeline ran 30 and produced 51
    # and nothing went red. No historical exemption here on purpose -- the line that states the counts
    # legitimately contains the word 验收, so exempting it would exempt the only line that matters.
    acc = truth.get("acceptance")
    bad = []
    if acc:
        for n, t in docs.items():
            for i, l in enumerate(lines_of(t)):
                # A line that explicitly names an OLDER archive (e.g. `acceptance_r111` when the newest
                # archive is `acceptance_r116`) is quoting that historical archive's own counts, not the
                # current pipeline's. Unqualified claims and claims naming the current archive are checked.
                named_arcs = re.findall(r"acceptance_[A-Za-z0-9_.-]+", l)
                if named_arcs and all(a != acc["dir"] for a in named_arcs):
                    continue
                for m in re.finditer("([0-9]+)\\s*\\u6761\\u547d\\u4ee4", l):
                    if int(m.group(1)) != acc["runs"]:
                        bad.append("%s:%d claims %s commands, %s has %d" % (n, i + 1, m.group(1), acc["dir"], acc["runs"]))
                for m in re.finditer("([0-9]+)\\s*/\\s*([0-9]+)\\s*\\u68c0\\u67e5", l):
                    if int(m.group(2)) != acc["checks"]:
                        bad.append("%s:%d claims %s checks, %s has %d" % (n, i + 1, m.group(2), acc["dir"], acc["checks"]))
                for m in re.finditer("([0-9]+)\\s*\\u6761\\u68c0\\u67e5", l):
                    if int(m.group(1)) != acc["checks"]:
                        bad.append("%s:%d claims %s checks, %s has %d" % (n, i + 1, m.group(1), acc["dir"], acc["checks"]))
    add("R9 the stated acceptance counts match the newest archive (%s)" % (acc["dir"] if acc else "none"),
        not bad and acc is not None, "; ".join(bad[:4]))
    # R10: "X files have no section" must be the real count, and the version list that IMMEDIATELY follows
    # it must contain only versions that really have none. The list is not read from anywhere else on the
    # line: a sentence can mention 无段 in passing and also mention 1.6.0/1.7.10/1.7.11 elsewhere, and none
    # of those are claims. (The first version of this rule read every version on the line and flagged
    # exactly that in HANDOFF.md:384 -- a guard that cries wolf gets disabled, so it was narrowed.)
    sv = truth.get("sectionVersions") or {}
    total = sum(v[1] for v in sv.values())
    sectionless = total - sum(v[0] for v in sv.values())
    bad = []
    pat = re.compile("\\u65e0\\u6bb5\\s*([0-9]+)\\s*\\u4efd\\s*[=:\\uff1a]?\\s*"
                     "((?:[0-9]+\\.[0-9]+(?:\\.[0-9]+)?(?:[\\u2013~-][0-9.]+)?)"
                     "(?:\\s*/\\s*[0-9.]+(?:[\\u2013~-][0-9.]+)?)*)")
    for n, t in docs.items():
        for i, l in enumerate(lines_of(t)):
            for m in pat.finditer(l):
                if int(m.group(1)) != sectionless:
                    bad.append("%s:%d says %s section-less files, the corpus has %d"
                               % (n, i + 1, m.group(1), sectionless))
                for tok in re.split("\\s*/\\s*", m.group(2).strip()):
                    vers = re.findall("[0-9]+\\.[0-9]+(?:\\.[0-9]+)?", tok)
                    if len(vers) >= 2 and re.search("[\\u2013~-]", tok):
                        lo = tuple(int(x) for x in vers[0].split(".")[:2])
                        hi = tuple(int(x) for x in vers[-1].split(".")[:2])
                        cand = [v for v in sv if lo <= tuple(int(x) for x in v.split(".")[:2]) <= hi]
                    else:
                        cand = vers
                    for v in cand:
                        if v in sv and sv[v][0] > 0:
                            bad.append("%s:%d calls %s section-less, but %d/%d of its files carry it"
                                       % (n, i + 1, v, sv[v][0], sv[v][1]))
    add("R10 a version called section-less really has none (and the count is exact)", not bad,
        "; ".join(bad[:4]))
    # R11: "the largest N files" must list exactly N. The paragraph wraps, so four lines are joined.
    bad = []
    for n, t in docs.items():
        ls = lines_of(t)
        for i, l in enumerate(ls):
            m = re.search("\\u6700\\u5927\\u7684\\s*([0-9]+)\\s*\\u4e2a\\u6587\\u4ef6", l)
            if not m:
                continue
            got = len(re.findall("\\*\\*[0-9][0-9,]*\\*\\*", chr(10).join(ls[i:i + 4])))
            if got != int(m.group(1)):
                bad.append("%s:%d says %s files, lists %d" % (n, i + 1, m.group(1), got))
    add("R11 a largest-N-files list contains exactly N entries", not bad, "; ".join(bad[:4]))
    # R12 (RF8b): a live document may not call an item UNDONE while its artifact exists. Each phrase carries
    # a negative marker AND a distinctive noun, so the positive sentences that legitimately name the same
    # artifact cannot trip it. Historical batch records are not in DOCS, so they are untouched: they are
    # allowed to describe the state of their own round.
    bad = []
    for rel, phrases in STATUS_ARTIFACTS:
        if not os.path.exists(os.path.join(HERE, rel)):
            continue
        for n, text in docs.items():
            flat = re.sub(r"\s+", "", text)
            for ph in phrases:
                if ph in flat:
                    bad.append("%s: %s says %s" % (rel, n, ph))
    add("R12 no live document calls a finished item undone", not bad, "; ".join(bad[:4]))
    return out


def selftest(app_path=None, exports_dir=None):
    # The selftest must be green under the SAME inputs as the run: with the live export directory it sees
    # a corpus the documents do not describe (the game is running), and the baseline check goes red for a
    # reason that has nothing to do with the mutations under test.
    truth = load_truth(app_path, exports_dir)
    base = dict((n, read(p)) for n, p in DOCS)
    res = audit(base, truth)
    bad = [r for r, ok, _d in res if not ok]
    print("baseline: %d rules, %d failing" % (len(res), len(bad)))
    for r in bad:
        print("   FAILING BASELINE: " + r.encode("ascii", "replace").decode("ascii"))
    ver, sha = truth["version"], (truth["sha"] or "")[:8]
    cases = [
        ("M1 a document forgets the current version", "R1",
         lambda d: d.__setitem__("plan", d["plan"].replace(ver, "1.7.6"))),
        ("M2 a document claims an older version is deployed", "R2",
         lambda d: d.__setitem__("handoff", d["handoff"] + "\n> \u5f53\u524d\u90e8\u7f72\u7248\u672c 1.7.6\n")),
        ("M2b a BATTLE described as latest must NOT trip R2 (negative control)", "R2",
         lambda d: d.__setitem__("plan", d["plan"] + "\n\u7528 1.7.6 \u6700\u65b0\u4e00\u573a\u5b9e\u6d4b\u3002\n")),
        ("M3 the deployed hash disappears from a status document", "R3",
         lambda d: d.__setitem__("index", d["index"].replace(sha, "DEADBEEF"))),
        ("M4 the schema is called 0.1-draft again", "R4",
         lambda d: d.__setitem__("dictionary", d["dictionary"] + "\nschemaVersion 0.1-draft\n")),
        ("M5 a corpus total says 15 files", "R5",
         lambda d: d.__setitem__("report", d["report"] + "\n\u5f53\u524d\u5171 15 \u4efd\u5bfc\u51fa:411001\u00d79\u3002\n")),
        ("M5b a SUBSET count must NOT trip R5 (negative control)", "R5",
         lambda d: d.__setitem__("plan", d["plan"] + "\n\u5168\u90e8 13 \u4efd\u5e26\u6bb5\u5bfc\u51fa\u91cd\u653e\u4e00\u81f4\u3002\n")),
        ("M6 the training ground is called comparable", "R6",
         lambda d: d.__setitem__("plan", d["plan"] + "\n9999 \u8bad\u7ec3\u573a\u53ef\u4f5c\u4e3a full \u57fa\u51c6\u3002\n")),
        ("M7 the unsplit attackPower claim returns", "R7",
         lambda d: d.__setitem__("plan", d["plan"] + "\nattackPower \u7684\u653b\u51fb\u529b\u52a0\u7b97\u672a\u62c6\u3002\n")),
        # RF0 (plan section 5.6): the guard used to check WORDS, not numbers. These three mutations are
        # the contradictions it could not see before: a stale command count, a version called
        # section-less that has a section, and a largest-N list that lists a different number.
        ("M9 a stated acceptance command count drifts", "R9",
         lambda d: d.__setitem__("status", d["status"] + "\n\u9a8c\u6536 99 \u6761\u547d\u4ee4 / 999 \u68c0\u67e5\u3002\n")),
        ("M10 a version that has a section is called section-less", "R10",
         lambda d: d.__setitem__("status", d["status"] + "\n\u65e0\u6bb5 13 \u4efd = 1.5.3\u20131.5.5 / 1.6.0\u3002\n")),
        # RF8b: the rule that keeps "current status" sentences honest needs its own falsifier.
        ("M12 a live document calls a finished item undone", "R12",
         lambda d: d.__setitem__("status", d["status"] + "\nRowViewModel \u672a\u505a\u3002\n")),
        ("M11 a largest-N list lists a different number", "R11",
         lambda d: d.__setitem__("status", d["status"] + "\n\u6700\u5927\u7684 3 \u4e2a\u6587\u4ef6: a **111**\u3001b **222**\u3002\n")),
    ]
    fails = 0
    for label, rule, mutate in cases:
        d = dict(base)
        mutate(d)
        got = [r for r, ok, _dd in audit(d, truth) if not ok]
        negative = "negative control" in label
        if negative:
            hit = not any(r.startswith(rule) for r in got)
        else:
            hit = any(r.startswith(rule) for r in got)
        print("  [%s] %s -- %s; failing=%s"
              % ("PASS" if hit else "FAIL", label, rule, [r.split()[0] for r in got]))
        if not hit:
            fails += 1
    # R8 must be falsifiable: diverge the offline list and require R8 to fail
    cs = truth["knownLimits"][0]
    py_bad = read(REPORT_JSON).replace(cs[-1] if cs else "zzz", "DIVERGED")
    py2 = known_limits(read(CONTRIB_CS), py_bad)[1]
    r8bad = not (cs == py2 and len(cs or []) == M_EXPECTED_LIMITS)
    print("  [%s] M8 the offline knownLimits list diverges -- R8 fails" % ("PASS" if r8bad else "FAIL"))
    if not r8bad:
        fails += 1
    print("---- selftest: %s" % ("PASS" if (fails == 0 and not bad) else "FAIL (%d)" % (fails + len(bad))))
    return 0 if (fails == 0 and not bad) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--applicability", default=None,
                    help="applicability scan to check R6 against (default: the fixed current report)")
    ap.add_argument("--exports", default=None,
                    help="export directory the corpus totals describe (default: the live directory; a batch passes its frozen snapshot)")
    a = ap.parse_args()
    if a.selftest:
        return selftest(a.applicability, a.exports)
    truth = load_truth(a.applicability, a.exports)
    docs = dict((n, read(p)) for n, p in DOCS)
    res = audit(docs, truth)
    print("doc convergence: version=%s schema=%s exports=%d (%s) sha=%s applicability=%s"
          % (truth["version"], truth["schema"], truth["exports"], truth["exportsDir"],
             (truth["sha"] or "?")[:8], truth["applicability"]))
    bad = 0
    for rule, ok, detail in res:
        print("  [%s] %s%s" % ("PASS" if ok else "FAIL", rule, ("  -- " + detail) if (detail and not ok) else ""))
        if not ok:
            bad += 1
    print("---- P1-B doc convergence: %s (%d/%d failing)" % ("PASS" if bad == 0 else "FAIL", bad, len(res)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())