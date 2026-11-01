using System;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R103: the max-HP (耐久) trace and the merged 承伤明细 timeline it feeds. Both production types are
	/// game-free (HpTrace is a pure store; the DetailPerspective row builders are strings), so the suite
	/// compiles and executes them -- the whole point being that the row text and the change detection are
	/// checked rather than eyeballed (the renderer that calls them is not in the suite).
	/// </summary>
	public static void HpTraceCases(Runner r)
	{
		r.Group("policy/hp-trace");
		var t = new HpTrace();
		r.True("no-baseline-before-any-reading", !t.HasBaseline);
		r.Eq("max-at-before-any-reading-is-0", t.MaxAt(5.0), 0);
		t.Add(1.0, 1000, true);                       // the baseline
		r.True("the-first-readable-reading-establishes-the-baseline", t.HasBaseline);
		r.Eq("the-first-reading-is-not-a-change", t.ChangeCount, 0);
		r.Eq("first-max-is-the-baseline", t.FirstMax, 1000);
		r.Eq("last-max-is-the-baseline", t.LastMax, 1000);
		t.Add(2.0, 1000, true);                       // unchanged
		r.Eq("an-unchanged-reading-is-not-a-change", t.ChangeCount, 0);
		t.Add(3.0, 1400, true);                       // rise
		r.Eq("a-rise-is-one-change", t.ChangeCount, 1);
		r.Eq("the-change-records-the-old-max", t.Changes[0].OldMax, 1000);
		r.Eq("the-change-records-the-new-max", t.Changes[0].NewMax, 1400);
		r.Eq("the-change-delta-is-signed", t.Changes[0].Delta, 400);
		t.Add(4.0, 1200, true);                       // fall
		r.Eq("a-fall-is-a-second-change", t.ChangeCount, 2);
		r.Eq("a-fall-has-a-negative-delta", t.Changes[1].Delta, -200);
		r.Eq("max-at-before-the-rise-is-the-baseline", t.MaxAt(2.5), 1000);
		r.Eq("max-at-after-the-rise-is-the-new-max", t.MaxAt(3.5), 1400);
		r.Eq("max-at-after-the-fall-is-the-latest", t.MaxAt(4.5), 1200);
		t.Add(5.0, 0, false);                         // unreadable
		r.Eq("an-unreadable-reading-is-counted", t.Unreadable, 1);
		r.Eq("an-unreadable-reading-is-not-a-change", t.ChangeCount, 2);
		r.Eq("the-unreadable-reading-did-not-move-the-max", t.LastMax, 1200);

		var c = new HpTrace();
		c.Add(0.0, 100, true);
		for (int i = 1; i <= HpTrace.MaxChanges + 5; i++) c.Add(i, 100 + i, true);
		r.Eq("the-cap-bounds-the-changes", c.ChangeCount, HpTrace.MaxChanges);
		r.Eq("refused-changes-are-counted", c.Dropped, 5);
		r.Eq("the-last-max-tracks-past-the-cap", c.LastMax, 100 + HpTrace.MaxChanges + 5);

		r.Group("ui/detail-timeline");
		r.True("extras-are-shown-on-the-taken-page-only",
		       DetailPerspective.TimelineShowsExtras(true) && !DetailPerspective.TimelineShowsExtras(false));
		r.Str("heal-line-shape", DetailPerspective.HealLine(3, "7.9s", "モネモネ", 1234, false),
		      "3. 7.9s ← モネモネ   回复 +1,234");
		r.Str("heal-line-unknown-source", DetailPerspective.HealLine(1, "2.0s", "?", 5, false),
		      "1. 2.0s ← 未知来源   回复 +5");
		r.Str("heal-line-self", DetailPerspective.HealLine(2, "3.0s", "メアリー", 10, true),
		      "2. 3.0s ← メアリー   回复 +10   [自身]");
		r.Str("maxhp-line-rise", DetailPerspective.MaxHpLine(3, "7.9s", 466506, 653108),
		      "3. 7.9s   上限 466,506 → 653,108   (+186,602)");
		r.Str("maxhp-line-fall-is-signed", DetailPerspective.MaxHpLine(1, "2.0s", 1000, 800),
		      "1. 2.0s   上限 1,000 → 800   (-200)");
		r.Str("timeline-header-taken-names-the-three-kinds", DetailPerspective.TimelineHeader(true),
		      "—— 逐条承伤 / 回复 / 上限变化(每页 20 秒;←/→ 翻页,滚轮/PgUp·PgDn 滚动)——");
		r.Str("timeline-header-dealt-is-plain", DetailPerspective.TimelineHeader(false),
		      "—— 逐条伤害(每页 20 秒;←/→ 翻页,滚轮/PgUp·PgDn 滚动)——");
		r.Eq("timeline-kind-order-hit-then-heal-then-maxhp",
		     (int)DetailPerspective.TimelineKind.Dmg * 100 + (int)DetailPerspective.TimelineKind.Heal * 10
		     + (int)DetailPerspective.TimelineKind.MaxHp, 12);

		r.Group("export/hp-trace");
		var et = new HpTrace();
		et.Add(1.0, 1000, true);
		et.Add(1.6, 1400, true);
		var erows = new System.Collections.Generic.List<HpTraceRow>();
		erows.Add(new HpTraceRow { Key = 3, Name = "城塞", Trace = et });
		var esb = new System.Text.StringBuilder();
		HpTraceWriter.AppendJson(esb, erows, 6);
		r.Str("hp-writer-bytes", esb.ToString(),
		      "{\"schemaVersion\":\"1.0\",\"method\":\"sampled-maxlife/1\",\"intervalMs\":200,\"sampledUnits\":6,"
		      + "\"units\":[{\"key\":3,\"name\":\"城塞\",\"firstMax\":1000,\"lastMax\":1400,\"unreadable\":0,"
		      + "\"dropped\":0,\"changes\":[{\"t\":1.60,\"from\":1000,\"to\":1400,\"delta\":400}]}]}");
	}
}
