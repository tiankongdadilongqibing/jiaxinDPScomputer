# -*- coding: utf-8 -*-
"""Encoding guard for the CURRENT doc set (2026-10-03 cleanup; extended 2026-10-04 round 6).

The 1.2.3-era file list died with that cleanup: the two 1.2.x changelists it watched were deleted.
The hazard it guards against did not -- this project has corrupted CJK files through a GBK console
twice (SESSION-STATE line 19). It watches every doc that is supposed to stay readable and exits
non-zero on damage (before the 2026-10-03 fix it only printed and returned 0).

Round 6 changes:
  * FILES now covers the whole live doc set (roadmap / acceptance record / decision report / census /
    N7 record / identity + atkadd studies / the contribution table report / the current rollback).
  * A file that cannot be decoded as UTF-8, or that is MISSING, is reported as damage instead of
    raising a traceback or being skipped.
  * --selftest demonstrates the red path in the same run (a gate nobody has seen go red is not a gate).
"""
import argparse, io, os, re, sys, tempfile

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)


def _r(*parts):
	return os.path.join(ROOT, *parts)


def _w(*parts):
	return os.path.join(WORK, *parts)


FILES = [
	_w('SESSION-STATE.md'),
	_w('ARCHITECTURE.md'),
	_w('POWER-FORMULA.md'),
	_w('HANDOFF.md'),
	# 2026-11-01:上一会话上下文卡死后的接续交接(R111 未收尾)
	_w('HANDOFF-2026-11-01-NEXT-SESSION.md'),
	_r('DpsMeter-文档索引.md'),
	_r('DpsMeter-使用说明-完整版.txt'),

	_w('REPORT-换人后总伤害为什么变低-20261003.txt'),
	_w('REPORT-解包与游戏内数据获取.md'),
	_w('src', 'MasterData', 'MasterDataNames.cs'),
	_w('src', 'Composition', 'AbilityRoster.cs'),
	_w('src', 'BuildInfo.cs'),
	_w('src', 'DpsMeter.csproj'),

	# 2026-10-03 阶段 A/B/C 交付物(CJK 必须保持可读)
	_w('CONTRIBUTION-DATA-DICTIONARY.md'),
	_w('PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN.md'),
	_w('contrib', 'report_text.py'),
	_w('src', 'Output', 'Contribution.cs'),
	_w('src', 'Output', 'ContributionSession.cs'),
	_r('dpsmeter_contrib.py'),

	# 2026-10-04 第 6 轮:当前文档集(现状快照 / 路线图 / 验收 / 决策 / 普查 / 目视 / 研究 / 回退)
	_w('PROJECT-STATUS.md'),
	# 2026-11-27 R117:交给执行 agent 的建模核验施工单(含社区做法出处与验收命令)
	_w('R117-战斗建模核验施工单.md'),
	_w('CONTRIBUTION-NEXT-PHASE-ROADMAP.md'),
	_w('RELEASE-1.7.11-ACCEPTANCE.md'),
	_w('DECISION-REPORT-411001.md'),
	_w('BUDGET-CENSUS.md'),
	_w('N7-PERF-AND-VISUAL-CHECKLIST.md'),
	_w('CONTRIBUTION-TABLE-REPORT.md'),
	_w('IDENTITY-CENSUS.md'),
	_w('IDENTITY-METADATA-DESIGN.md'),
	_w('ATKADD-MODEL-AUDIT.md'),
	_w('atkadd_sensitivity_result.md'),
	_w('ROLLBACK-1.7.11.md'),

	# 2026-10-04 RF0/RF1:仓库边界、基线清单、批次输入快照(都有 CJK,都必须保持可读)
	_r('REPO-BOUNDARY.md'),
	_w('baseline-manifest.json'),
	_w('batch-inputs-rf0.json'),
	_w('REFACTOR-BATCH-RF0-RF2.md'),
	_w('REFACTOR-BATCH-RF3.md'),
	_w('STATE-LIFETIME-MATRIX.md'),
	_w('REFACTOR-BATCH-RF4.md'),
	_w('REFACTOR-BATCH-RF4B.md'),
	_w('REFACTOR-BATCH-RF4C.md'),
	_w('CACHE-SEMANTICS-ADR.md'),
	_w('REFACTOR-BATCH-RF5A.md'),
	_w('REFACTOR-BATCH-RF4D.md'),
	_w('TOOL-REGISTRY.md'),
	_w('REFACTOR-BATCH-RF7A.md'),
	_w('REFACTOR-BATCH-RF4E.md'),
	_w('REFACTOR-BATCH-RF5B.md'),
	_w('REFACTOR-BATCH-RF5C.md'),
	_w('REFACTOR-BATCH-RF5D.md'),
	_w('REFACTOR-BATCH-RF5E.md'),
	_w('REFACTOR-BATCH-RF6A.md'),
	_w('REFACTOR-BATCH-RF3C.md'),
	_w('REFACTOR-BATCH-RF4F.md'),
	_w('REFACTOR-BATCH-RF7B.md'),
	_w('REFACTOR-BATCH-RF5F.md'),
	_w('REFACTOR-BATCH-RF5G.md'),
	_w('REFACTOR-BATCH-RF4G.md'),
	_w('REFACTOR-BATCH-RF8A.md'),
	_w('REFACTOR-BATCH-RF8B.md'),
	_w('REFACTOR-BATCH-RF4H.md'),
	_w('REFACTOR-BATCH-RF7C.md'),
	_w('ARCHIVE-INDEX.md'),
	_w('REFACTOR-BATCH-RF7D.md'),
	_w('REFACTOR-BATCH-RF5H.md'),
	_w('REFACTOR-BATCH-RF7E.md'),
	_w('REFACTOR-BATCH-RF7F.md'),
	_w('REFACTOR-BATCH-RF7G.md'),
	_w('REFACTOR-BATCH-RF7H.md'),
	_w('REFACTOR-BATCH-RF7I.md'),
	_w('REFACTOR-BATCH-RF7J.md'),
	_w('REFACTOR-BATCH-RF7K.md'),
	_w('REFACTOR-BATCH-RF7L.md'),
	_w('REFACTOR-BATCH-RF7M.md'),
	_w('REFACTOR-BATCH-RF7N.md'),
	_w('REFACTOR-BATCH-R41.md'),
	_w('REFACTOR-BATCH-R42.md'),
	_w('REFACTOR-BATCH-R43.md'),
	_w('REFACTOR-BATCH-R44.md'),
	_w('REFACTOR-BATCH-R45.md'),
	_w('REFACTOR-BATCH-R46.md'),
	_w('REFACTOR-BATCH-R47.md'),
	_w('REFACTOR-BATCH-R48.md'),
	_w('REFACTOR-BATCH-R49.md'),
	_w('REFACTOR-BATCH-R50.md'),
	_w('REFACTOR-BATCH-R51.md'),

	# R52: 未识别规则种类的定位报告 + 证据提取流程 + 本轮批次记录(CJK 必须保持可读)
	_w('REPORT-未识别规则种类-R52.md'),
	_w('EXTRACTION-FLOW.md'),
	_w('REFACTOR-BATCH-R52.md'),
	_w('REFACTOR-BATCH-R53.md'),
	_w('REFACTOR-BATCH-R54.md'),
	_w('REFACTOR-BATCH-R55.md'),
	_w('BATTLE-REFERENCE-IMPLEMENTATION-PLAN.md'),

	# R56: 战斗编号 / 精确选场(面向用户的报告 + 逐轮记录)
	_w('REPORT-精确选场-R56.md'),
	_w('REFACTOR-BATCH-R56.md'),

	# R57: 战斗引用绑定持久文件(实机发现)
	_w('REFACTOR-BATCH-R57.md'),
	_w('REFACTOR-BATCH-R60.md'),
	_w('REFACTOR-BATCH-R61.md'),
	_w('REFACTOR-BATCH-R62.md'),
	# R63: 自动技能主表转储 + 冷却单位规则
	_w('REFACTOR-BATCH-R63.md'),
	# R64: 自动技能的 Skill 侧实例 + 充能 + 发动时刻
	_w('REFACTOR-BATCH-R64.md'),
	# R65: 实机证伪 R63 的 ×30(删错数 / 删被证伪的规则 / 修探针)
	_w('REFACTOR-BATCH-R65.md'),
	# R66: 技能发动时刻做成悬浮窗的一页(F4 换岗)+ 用 9 场语料修正两条口径
	_w('REFACTOR-BATCH-R66.md'),
	# R67: 用户截图核对时间表(并N条M格 / 时间格加宽 / 奥义换通道 / gameIdx 结案)
	_w('REFACTOR-BATCH-R67.md'),
	# R69: 调用 ≠ 发动(Using 判据 / 折叠窗口改成技能自己的冷却 / 试N / 删 rec 通道)
	_w('REFACTOR-BATCH-R69.md'),
	# R70: 敌方技能混进我方时间表(三路统一团队判据)+ 一行的发动时刻放不下就往下撑
	_w('REFACTOR-BATCH-R70.md'),
	# R71: 战斗钟的原点对齐到游戏自己的战斗开始(开局补回 0.90 s;方案 B)
	_w('REFACTOR-BATCH-R71.md'),
	# R72: 让原点修正真正落地(在创建 session 处对齐 + 未定案前扣住开局事件再按到达时刻重放)
	_w('REFACTOR-BATCH-R72.md'),
	# R74: 校准仪的读数单位(初动改读 m_firstCoolTimeFrame)+ 拒因具名 + [CLOCK] calib 行 + 时间线进证据包
	_w('REFACTOR-BATCH-R74.md'),
	# R75: 「被吸收/无效化」探针(先读后命名:受击方 Life / Character.Barrier / 无敌族标志 → 分类)
	_w('REFACTOR-BATCH-R75.md'),
	# R76: 超量命中单独判定(落地 = nominal − res、溢出 = res;Life 读数优先) + 关键行独立行预算
	_w('REFACTOR-BATCH-R76.md'),
	# R77: `[ABSPROBE] sum` 一行的两个报告层缺陷(计数与金额同族群、`None` 补计数器)
	_w('REFACTOR-BATCH-R77.md'),
	# 会心逐击可观测性调查 + 折衷方案(报告,非逐轮记录)
	_w('REPORT-CRIT-OBSERVABILITY.md'),
	# R78 批次:两个词正名(文本层,不改数值) + 解除互斥把 ×1.5 会心放回同一行
	_w('REFACTOR-BATCH-R78.md'),
	# R79 批次:受击来源拆分(新导出段 takenBreakdown + F3 页面,不改已发布数值)
	_w('REFACTOR-BATCH-R79.md'),
	# R80 批次:受击来源活过战斗结束 + 不再折叠(段自述 1.1)+ 修掉 1.7.29 写坏导出的引号缺陷
	_w('REFACTOR-BATCH-R80.md'),
	# R81 批次:受击来源拆分页的分节配色(每个子表标签行一种鲜艳颜色;页面字符串一字未改)
	_w('REFACTOR-BATCH-R81.md'),
	# R82 批次:快捷键行可点击(F3 与用户其他程序冲突时的鼠标通路;键盘行为一字未改)
	_w('REFACTOR-BATCH-R82.md'),
	# R83 批次:受击来源拆分页的两处显示缺陷(占比列加宽一格不再与击数贴字;桶子表列名 金额→伤害)
	_w('REFACTOR-BATCH-R83.md'),
	# R84 批次:受击来源拆分页一页一个角色 + 表上方的角色列表(点名字换人;键盘行为一字未改)
	_w('REFACTOR-BATCH-R84.md'),
]


def scan(paths):
	rows, bad = [], 0
	for f in paths:
		if not os.path.isfile(f):
			rows.append({"file": f, "bytes": 0, "cjk": 0, "fffd": 0, "moji": 0, "decode": "MISSING", "bad": 1})
			bad += 1
			continue
		b = io.open(f, "rb").read()
		try:
			t = b.decode("utf-8")
			dec = "OK"
		except UnicodeDecodeError:
			t, dec = b.decode("utf-8", "replace"), "DECODE-ERROR"
		cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
		rep = t.count("\ufffd")
		moji = len(re.findall(r"[\u00c3\u00e3\u00e5][\u0080-\u00bf]", t))
		dmg = rep + moji + (0 if dec == "OK" else 1)
		bad += dmg
		rows.append({"file": f, "bytes": len(b), "cjk": cjk, "fffd": rep, "moji": moji,
		             "decode": dec, "bad": dmg})
	return rows, bad


def selftest():
	tmp = tempfile.mkdtemp(prefix="docs123_selftest_")
	cases = []

	def mk(name, data):
		p = os.path.join(tmp, name)
		io.open(p, "wb").write(data)
		return p

	good = mk("good.md", u"正常的中文文档 ok\n".encode("utf-8"))
	fffd = mk("fffd.md", u"损坏 \ufffd 字符\n".encode("utf-8"))
	moji = mk("moji.md", (u"mojibake " + u"\u00c3\u00a4" + u"\n").encode("utf-8"))
	raw = mk("raw.md", b"\xff\xfe not utf-8\n")
	missing = os.path.join(tmp, "does-not-exist.md")
	for label, paths, want_red in (("clean", [good], False),
	                               ("U+FFFD", [fffd], True),
	                               ("mojibake", [moji], True),
	                               ("non-utf8", [raw], True),
	                               ("missing-file", [missing], True)):
		rows, bad = scan(paths)
		red = bad > 0
		cases.append({"case": label, "want_red": want_red, "got_red": red, "pass": red == want_red})
	# the real set must not have rotted: every listed document exists
	rows, bad = scan(FILES)
	miss = [os.path.basename(r["file"]) for r in rows if r["decode"] == "MISSING"]
	cases.append({"case": "all %d listed docs exist" % len(FILES), "want_red": False,
	              "got_red": bool(miss), "pass": not miss})
	for c in cases:
		print("%-34s want_red=%-5s got_red=%-5s %s" % (c["case"], c["want_red"], c["got_red"],
		                                                "ok" if c["pass"] else "FAIL"))
	m = [os.path.basename(r["file"]) for r in rows if r["decode"] == "MISSING"]
	if m:
		print("missing: %s" % ", ".join(m))
	failed = [c for c in cases if not c["pass"]]
	print("selftest: %d case(s), %d failed" % (len(cases), len(failed)))
	try:
		import shutil
		shutil.rmtree(tmp, ignore_errors=True)
	except Exception:
		pass
	return 1 if failed else 0


def main(argv=None):
	ap = argparse.ArgumentParser(description="encoding guard for the current doc set")
	ap.add_argument("--selftest", action="store_true", help="demonstrate the red path on synthetic files")
	a = ap.parse_args(argv)
	if a.selftest:
		return selftest()
	rows, bad = scan(FILES)
	for r in rows:
		print("%-46s bytes=%-8d cjk=%-6d U+FFFD=%-3d mojibake=%-3d %s"
		      % (os.path.basename(r["file"]), r["bytes"], r["cjk"], r["fffd"], r["moji"], r["decode"]))
	print("files=%d" % len(rows))
	print("TOTAL DAMAGE MARKERS: %d" % bad)
	return 1 if bad else 0


if __name__ == "__main__":
	sys.exit(main())
