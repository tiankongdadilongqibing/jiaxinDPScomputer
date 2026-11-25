using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R114 probe (2026-11-16): the three amounts one hit can carry, and which of them the meter publishes
	/// TODAY. Every number below is a measured one from battle_411001_20261115_231400-003 (quest 411001):
	/// ショゴス was hit for nominal 576,015 while its Life before the hit was 500,000, the call returned
	/// 76,015 (= the overflow), and the meter booked 76,015 as the hit's damage -- which is the complaint
	/// this round exists to answer ("why is the settled damage the overflow, not damage minus overflow").
	///
	/// The suite pins BOTH the correct decomposition and today's published value on purpose: the fix will
	/// change `Published`, and that change must be a visible, deliberate edit of a pinned expectation rather
	/// than a silent drift.
	/// </summary>
	internal static void OverflowAccountingCases(Runner r)
	{
		r.Group("policy/overflow-accounting");

		// ---- the measured ショゴス hit ------------------------------------------------------------
		// nominal 576,015, return 76,015, Life before 500,000, Life after 500,000 (fixed pool: no movement).
		r.Eq("an-oversized-hit-settles-for-nominal-minus-the-overflow",
			OverflowAccountingPolicy.Landed(576015, 76015), 500000);
		r.True("an-oversized-hit-is-oversized", OverflowAccountingPolicy.IsOversized(76015));
		r.True("a-hit-with-no-overflow-is-not-oversized", !OverflowAccountingPolicy.IsOversized(0));
		// R114 fix (1.7.63): an oversized hit now publishes Landed = nominal - overflow (500,000),
		// not the raw overflow return (76,015).
		r.Eq("an-oversized-hit-publishes-nominal-minus-the-overflow",
			OverflowAccountingPolicy.Published(576015, 76015), 500000);
		r.Eq("a-withheld-hit-publishes-zero",
			OverflowAccountingPolicy.Published(500000, 500000), 0);
		r.Eq("published-never-goes-negative",
			OverflowAccountingPolicy.Published(1000, 4000), 0);

		// ---- the same battle's ordinary hit -------------------------------------------------------
		// 397,575 with no overflow: published, nominal and landed coincide, which is why the defect is
		// invisible on every hit that did not overkill.
		r.Eq("a-hit-that-fits-publishes-its-nominal",
			OverflowAccountingPolicy.Published(397575, 0), 397575);
		r.Eq("a-hit-that-fits-lands-in-full",
			OverflowAccountingPolicy.Landed(397575, 0), 397575);

		// ---- withheld / fixed-pool shape ----------------------------------------------------------
		// The return claims an overflow at least as large as the nominal: nothing can have entered 耐久.
		// Kept apart from "landed is 0" so a pool object never reads as "the hit was absorbed".
		r.True("a-return-at-or-above-the-nominal-is-withheld", OverflowAccountingPolicy.IsWithheld(500000, 500000));
		r.True("an-ordinary-overflow-is-not-withheld", !OverflowAccountingPolicy.IsWithheld(576015, 76015));
		r.Eq("a-withheld-hit-lands-nothing", OverflowAccountingPolicy.Landed(500000, 500000), 0);

		// ---- Life corroboration (the R76 law, per hit) --------------------------------------------
		r.True("a-drop-equal-to-nominal-minus-overflow-corroborates-landed",
			OverflowAccountingPolicy.CorroboratesLanded(500000, 576015, 76015));
		r.True("a-drop-equal-to-the-whole-nominal-corroborates-nominal",
			OverflowAccountingPolicy.CorroboratesNominal(576015, 576015));
		r.True("a-pool-object-corroborates-neither",
			!OverflowAccountingPolicy.CorroboratesLanded(0, 576015, 76015)
			&& !OverflowAccountingPolicy.CorroboratesNominal(0, 576015));

		// ---- floor ---------------------------------------------------------------------------------
		// A return above the nominal (a fully withheld hit) must not produce a negative "landed".
		r.Eq("landed-never-goes-negative", OverflowAccountingPolicy.Landed(1000, 4000), 0);

		// ---- R116 (1.7.64): legacy counterfactual + post-hit heal/revive corroboration ------------
		r.Eq("legacy-published-returns-overflow-on-oversized-hit",
			OverflowAccountingPolicy.LegacyPublished(576015, 76015), 76015);
		r.Eq("legacy-published-returns-nominal-when-hit-fits",
			OverflowAccountingPolicy.LegacyPublished(397575, 0), 397575);
		r.True("life-after-above-before-counts-as-healed",
			OverflowAccountingPolicy.LifeHealedAfter(10000, 50000));
		r.True("life-after-at-or-below-before-is-not-healed",
			!OverflowAccountingPolicy.LifeHealedAfter(10000, 10000)
			&& !OverflowAccountingPolicy.LifeHealedAfter(10000, 0));
		r.True("oversized-hit-with-instant-heal-corroborates-when-landed-equals-life-before",
			OverflowAccountingPolicy.CorroboratesOversized(10000, 50000, 15000, 5000));
		r.True("oversized-hit-with-instant-heal-mismatches-when-landed-differs-from-life-before",
			!OverflowAccountingPolicy.CorroboratesOversized(10000, 50000, 15000, 7000));
		r.True("oversized-hit-on-fixed-pool-object-still-fails-corroboration",
			!OverflowAccountingPolicy.CorroboratesOversized(500000, 500000, 576015, 76015));

		// ---- R113 probe: the granted step's identity, as it reaches the export ---------------------
		// The dedupe key for the duplicate 被伤害-50% can only be decided from these bytes, so the writer
		// is executed here instead of being trusted to a real battle.
		r.Group("model/fold-step");
		var sb = new System.Text.StringBuilder();
		var given = new FoldContext();
		given.Add("vic", "given", "given#0/1006/50", 0.5, "被伤害-50%(赋予)", null,
			2, "GiveTalent(2)", 12345L, 67890L);
		given.Steps[0].AppendJson(sb);
		r.Str("a-given-step-carries-its-copy-index-condition-and-identity", sb.ToString(),
			"{\"side\":\"vic\",\"kind\":\"given\",\"origin\":\"given#0/1006/50\",\"factor\":0.5,"
			+ "\"label\":\"被伤害-50%(赋予)\",\"gi\":2,\"cond\":\"GiveTalent(2)\","
			+ "\"tptr\":12345,\"tdptr\":67890}");

		sb.Length = 0;
		var text = new FoldContext();
		text.Add("atk", "text", "text#1/78/c0", 1.12, "与ダメージ+12％");
		text.Steps[0].AppendJson(sb);
		r.Str("a-plain-step-is-unchanged-by-the-probe", sb.ToString(),
			"{\"side\":\"atk\",\"kind\":\"text\",\"origin\":\"text#1/78/c0\",\"factor\":1.12,"
			+ "\"label\":\"与ダメージ+12％\"}");

		// A failed read must stay ABSENT rather than be written as zero: "0" would be a talent id.
		sb.Length = 0;
		var unread = new FoldContext();
		unread.Add("vic", "given", "given#3/1006/-15", 1.15, "被伤害+15%(赋予)");
		unread.Steps[0].AppendJson(sb);
		r.Str("an-unread-given-step-emits-no-probe-keys", sb.ToString(),
			"{\"side\":\"vic\",\"kind\":\"given\",\"origin\":\"given#3/1006/-15\",\"factor\":1.15,"
			+ "\"label\":\"被伤害+15%(赋予)\"}");
	}
}
