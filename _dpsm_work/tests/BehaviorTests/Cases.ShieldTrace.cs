using System.Collections.Generic;
using System.Text;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R94: the F6 承伤明细 page gained a 护盾 (バリア) column, fed by a TIMER sample of
	/// `Character.Barrier.mLife` rather than by the events the page walks.
	///
	/// WHY THE SAMPLING RULE IS THE SUBJECT. MEASURED 2026-10-10 (quest 411001, plugin 1.7.43): a shield that
	/// nullifies an attack stops it before `BattleObject.Damage` is called on the character, so the shielded
	/// units recorded 0 / 1 / 2 hits while their shields drained `14967 -> 0`, and `[ABSPROBE] sum ...
	/// active=0` says no hit ever landed on an active shield. The remaining value therefore exists ONLY as a
	/// timeline, and the three verdicts a reader has to be able to check are exactly the three the renderer
	/// depends on: what "no shield" means, that a value of 0 is a READING rather than an absence, and that an
	/// expired shield stops being reported at the instant it expires (a drained shield reported as a leftover
	/// amount would be a lie in the same direction as the bug this repo keeps re-finding).
	/// </summary>
	internal static void ShieldTraceCases(Runner r)
	{
		r.Group("ui/shield-trace");

		// ---- nothing observed yet ----------------------------------------------------------------------
		ShieldTrace empty = new ShieldTrace();
		r.True("a-unit-with-no-sample-has-no-shield",
			!empty.Any && !empty.EverActive && empty.Count == 0 && empty.LifeAt(5.0) == null);

		// A unit is sampled from the moment the battle starts, so its FIRST reading is usually "off". That is
		// a recorded sample and must still answer "no shield", not "a shield worth 0".
		ShieldTrace offFirst = new ShieldTrace();
		offFirst.Add(1.0, 0, false, true);
		r.True("an-initial-off-reading-is-not-a-shield",
			offFirst.Any && !offFirst.EverActive && offFirst.LifeAt(0.5) == null && offFirst.LifeAt(9.0) == null);

		// ---- the grant, then the drain (the measured shape) ----------------------------------------------
		ShieldTrace drain = new ShieldTrace();
		drain.Add(1.97, 0, false, true);
		drain.Add(19.57, 14967, true, true);      // team-wide grant: three units become 14967 at once
		drain.Add(20.97, 12467, true, true);
		drain.Add(24.43, 9967, true, true);
		r.True("a-hit-before-the-grant-sees-no-shield",
			drain.LifeAt(1.97) == null && drain.LifeAt(19.0) == null);
		r.True("the-remaining-value-is-the-latest-sample-at-or-before-the-hit",
			drain.LifeAt(19.57) == 14967 && drain.LifeAt(20.0) == 14967
			&& drain.LifeAt(20.97) == 12467 && drain.LifeAt(24.43) == 9967 && drain.LifeAt(99.0) == 9967);
		r.True("the-drain-lowers-the-value-monotonically-here",
			drain.Peak == 14967 && drain.EverActive && drain.LastActive && drain.LastLife == 9967);

		// ---- expiry --------------------------------------------------------------------------------------
		ShieldTrace expired = new ShieldTrace();
		expired.Add(53.10, 2057, true, true);
		expired.Add(58.90, 0, false, true);       // the measured end of a shield: off, life back to 0
		r.True("an-expired-shield-stops-being-reported-at-its-off-sample",
			expired.LifeAt(55.0) == 2057 && expired.LifeAt(58.90) == null && expired.LifeAt(70.0) == null);
		r.True("an-expired-shield-keeps-its-peak-for-the-digest",
			expired.EverActive && expired.Peak == 2057 && !expired.LastActive);

		// ---- "0" is a reading, not an absence ------------------------------------------------------------
		ShieldTrace spent = new ShieldTrace();
		spent.Add(1.0, 0, false, true);
		spent.Add(2.0, 0, true, true);            // ACTIVE but worth nothing -- a different statement
		r.True("an-active-shield-worth-zero-is-not-the-same-as-no-shield",
			spent.LifeAt(2.0) == 0 && spent.LifeAt(0.5) == null && spent.EverActive);

		// ---- an unreadable reading must not invent a number ----------------------------------------------
		ShieldTrace unreadable = new ShieldTrace();
		unreadable.Add(1.0, 100, true, true);
		unreadable.Add(2.0, 0, true, false);      // read failed: `0` here is a placeholder, never a value
		r.True("an-unreadable-sample-does-not-move-the-last-value-nor-the-peak",
			unreadable.LastLife == 100 && unreadable.Peak == 100 && unreadable.LastActive);

		// ---- the cap -------------------------------------------------------------------------------------
		ShieldTrace capped = new ShieldTrace();
		for (int i = 0; i < ShieldTrace.MaxSamples + 3; i++) capped.Add(i, i + 1, true, true);
		r.True("the-cap-bounds-the-timeline-and-counts-what-it-refused",
			capped.Count == ShieldTrace.MaxSamples && capped.Dropped == 3);

		// ---- the words -----------------------------------------------------------------------------------
		r.Str("the-per-hit-suffix-prints-the-value-at-that-instant",
			DetailPerspective.ShieldSuffix(12879), "   护盾 余 12,879");
		r.Str("a-spent-but-active-shield-prints-its-zero",
			DetailPerspective.ShieldSuffix(0), "   护盾 余 0");
		r.Str("no-shield-at-that-instant-prints-nothing",
			DetailPerspective.ShieldSuffix(null), "");
		r.Str("the-pinned-digest-names-the-peak-and-the-final-value",
			DetailPerspective.ShieldSummary(true, 15534, true, 34, 0),
			" · 护盾 峰值 15,534 · 末 34");
		r.Str("an-expired-shield-reports-a-final-zero-not-a-leftover",
			DetailPerspective.ShieldSummary(true, 14967, false, 0, 0),
			" · 护盾 峰值 14,967 · 末 0");
		r.Str("a-unit-that-never-carried-a-shield-gets-no-digest",
			DetailPerspective.ShieldSummary(false, 0, false, 0, 0), "");

		// ---- THE invariant: the suffix and the lookup are the same verdict -------------------------------
		// The renderer calls ShieldSuffix(trace.LifeAt(e.T)); if these two ever disagreed, a hit that landed
		// with no shield up would print one, which is exactly the kind of "looks like a measurement" that
		// this repository's probes exist to prevent.
		r.True("the-suffix-prints-exactly-when-the-lookup-found-a-shield",
			DetailPerspective.ShieldSuffix(drain.LifeAt(19.57)) == "   护盾 余 14,967"
			&& DetailPerspective.ShieldSuffix(drain.LifeAt(19.0)) == ""
			&& DetailPerspective.ShieldSuffix(expired.LifeAt(58.90)) == "");

		// ---- R95: the drop IS the hit record -----------------------------------------------------------
		// A fully-absorbed attack leaves no event, so the drop in the sampled value is the only trace it
		// leaves. RE-CHECKED 2026-10-10: within +-0.6 s of every one of the ten measured drains there is not
		// a single event naming the shielded unit, which is why the record has to come from here.
		r.True("a-drop-in-an-active-shield-is-recorded-as-an-absorbed-hit",
			drain.Absorbs.Count == 2
			&& drain.Absorbs[0].T == 20.97 && drain.Absorbs[0].Amount == 2500
			&& drain.Absorbs[1].T == 24.43 && drain.Absorbs[1].Amount == 2500
			&& drain.AbsorbedTotal == 5000);
		r.True("a-grant-is-a-rise-and-is-never-recorded-as-a-hit",
			drain.Absorbs.Count == 2);                    // the 0 -> 14967 grant added nothing

		// ...and the same holds for a re-grant while the shield is STILL UP, which is the shape the measured
		// battle actually produced (`24.43:9967 -> 29.27:15057`, a team-wide top-up). A rise is never a hit
		// in either direction; if it were, the block would report negative damage.
		ShieldTrace refresh = new ShieldTrace();
		refresh.Add(24.43, 9967, true, true);
		refresh.Add(29.27, 15057, true, true);
		refresh.Add(31.83, 12557, true, true);
		r.True("a-refresh-while-the-shield-is-up-is-not-a-hit",
			refresh.Absorbs.Count == 1 && refresh.Absorbs[0].Amount == 2500 && refresh.AbsorbedTotal == 2500);
		r.True("an-absorbed-hit-leaves-the-shield-up",
			drain.Absorbs[0].Kind == AbsorbKind.Absorbed
			&& drain.Absorbs[1].Kind == AbsorbKind.Absorbed
			&& drain.Absorbs[0].GapSeconds > 1.39 && drain.Absorbs[0].GapSeconds < 1.41);
		r.True("a-drop-that-turns-the-shield-off-is-flagged-not-asserted",
			expired.Absorbs.Count == 1 && expired.Absorbs[0].Amount == 2057
			&& expired.Absorbs[0].Kind == AbsorbKind.Ended
			&& expired.Absorbs[0].GapSeconds > 5.79 && expired.Absorbs[0].GapSeconds < 5.81);

		// An UNREADABLE reading arrives as a placeholder 0; booking that as an absorption would report the
		// whole shield as eaten by a read failure.
		ShieldTrace unreadDrop = new ShieldTrace();
		unreadDrop.Add(1.0, 5000, true, true);
		unreadDrop.Add(2.0, 0, true, false);
		r.True("an-unreadable-reading-is-never-an-absorption",
			unreadDrop.Absorbs.Count == 0 && unreadDrop.AbsorbedTotal == 0);

		// ...and neither is a change while no shield was up.
		ShieldTrace offDrop = new ShieldTrace();
		offDrop.Add(1.0, 0, false, true);
		offDrop.Add(2.0, 0, false, true);
		r.True("a-reading-with-no-shield-up-produces-no-hit",
			offDrop.Absorbs.Count == 0);

		// The absorb list is bounded by the SAMPLE cap (a drop needs a sample to be seen), so a truncated
		// trace shows up as `Dropped`, never as a silently short absorb list.
		ShieldTrace absorbCap = new ShieldTrace();
		absorbCap.Add(0, 100000, true, true);
		for (int i = 1; i <= ShieldTrace.MaxSamples + 4; i++) absorbCap.Add(i, 100000 - i, true, true);
		r.True("the-absorb-list-is-bounded-by-the-sample-cap-and-that-is-counted",
			absorbCap.Count == ShieldTrace.MaxSamples && absorbCap.Dropped == 5
			&& absorbCap.Absorbs.Count == ShieldTrace.MaxSamples - 1);

		// ---- R95: the words ----------------------------------------------------------------------------
		// R100 reworded the title: the block is the unit's shield TIMELINE (grants + drops), and it says how
		// many of each -- MEASURED 2026-10-11 (quest 411001, 1.7.51) メアリー's shield stood from t=2.9 s and
		// was first hit at t=78.6 s, so a header counting only drops implied it had existed for 21 s.
		r.Str("the-absorb-block-title-names-its-provenance-and-the-total",
			DetailPerspective.ShieldBlockTitle(5, 5, 32042),
			"—— 护盾时间线(采样推得;授予 5 次 · 吸收 5 条 · 合计 32,042;来源不可读) ——");
		r.Str("a-title-counts-the-grants-beside-the-absorbs",
			DetailPerspective.ShieldBlockTitle(1, 0, 0),
			"—— 护盾时间线(采样推得;授予 1 次 · 吸收 0 条 · 合计 0;来源不可读) ——");
		r.Str("a-capped-block-says-it-was-capped",
			DetailPerspective.AbsorbTailRow(60, 137),
			"… 仅显示前 60 条,共 137 条");
		// R95a: the block used to be paged with the per-hit list, so a unit hit 12 times printed 3 rows and
		// メアリー -- whose 5 absorbs all sit at t=77..94 s -- printed NO block at all on page 1. The rule is
		// "all of them, capped", and it lives in a pure function precisely because the renderer it fixes
		// cannot be compiled into this suite.
		r.True("every-observed-absorb-is-shown-up-to-the-cap",
			DetailPerspective.AbsorbRowsToShow(0) == 0
			&& DetailPerspective.AbsorbRowsToShow(1) == 1
			&& DetailPerspective.AbsorbRowsToShow(12) == 12
			&& DetailPerspective.AbsorbRowsToShow(DetailPerspective.AbsorbMaxRows) == DetailPerspective.AbsorbMaxRows
			&& DetailPerspective.AbsorbRowsToShow(137) == DetailPerspective.AbsorbMaxRows);
		r.Str("an-absorbed-hit-prints-its-amount-and-what-is-left",
			DetailPerspective.AbsorbLine(1, "20.9s", 2500, false, 12467),
			"20.9s  1. 护盾 -2,500   余 12,467   (来源不可读)");
		r.Str("a-drop-that-ended-the-shield-says-it-is-ambiguous",
			DetailPerspective.AbsorbLine(2, "58.9s", 2057, true, null),
			"58.9s  2. 护盾 -2,057   护盾结束(可能为吸收,也可能为到期)   (来源不可读)");
		r.Str("a-unit-whose-shield-ate-everything-is-not-a-quiet-unit",
			DetailPerspective.NoTakenLine(true, 4, 5),
			"(该角色本场没有落地的受击事件;护盾吸收了 4 次,见下)");
		// R100's third case: a shield that was granted and never hit. Saying "护盾吸收了 0 次" here would be
		// wrong as well as useless.
		r.Str("a-unit-whose-shield-was-only-ever-granted-says-that",
			DetailPerspective.NoTakenLine(false, 0, 3),
			"(该角色本场没有落地的受击事件;护盾被授予 3 次,一次都没被打到,见下)");
		r.Str("a-unit-nothing-touched-keeps-the-old-sentence",
			DetailPerspective.NoTakenLine(false, 0, 0), "(该角色本场没有受击事件)");
		r.Str("the-digest-adds-the-absorbed-total-when-there-is-one",
			DetailPerspective.ShieldSummary(true, 15534, false, 0, 5000),
			" · 护盾 峰值 15,534 · 末 0 · 吸收 5,000");

		// ---- R99: a failed read is NOT an observation ---------------------------------------------------
		// Before R99 an unreadable reading was appended as a placeholder (active=false, life=0). That did two
		// kinds of damage: LifeAt answered "no shield" for that instant and the whole stretch up to the next
		// active sample, AND the placeholder became the drop baseline, so the NEXT real drop failed the
		// `_prevActive` test and vanished. The shape below is the loss exactly: 10000 (up) -> read fails ->
		// 7500 (up) used to book NOTHING, while the shield had really absorbed 2,500.
		ShieldTrace gap = new ShieldTrace();
		gap.Add(1.0, 10000, true, true);
		gap.Add(2.0, 0, false, false);            // the read failed; the 0 is a placeholder, not a reading
		gap.Add(3.0, 7500, true, true);           // 2,500 really was absorbed in between
		r.True("a-failed-read-does-not-swallow-the-next-real-drop",
			gap.Absorbs.Count == 1 && gap.Absorbs[0].Amount == 2500 && gap.AbsorbedTotal == 2500);
		r.Eq("a-failed-read-is-counted-so-the-gap-is-visible", gap.Unreadable, 1);
		r.Eq("and-it-is-not-stored-as-a-sample", gap.Count, 2);
		r.True("and-the-timeline-still-answers-for-the-instant-it-could-not-read",
			gap.LifeAt(2.5) == 10000 && gap.LifeAt(1.0) == 10000);

		// ---- R99: the cadence contract -----------------------------------------------------------------
		// Only CHANGES are stored, so the cadence does not change how many samples exist -- it changes how
		// many hits fit inside one, and the measured attack cadence on a shielded unit (0.17-0.20 s) was the
		// same order as the old single 200 ms interval.
		r.True("the-sampler-runs-faster-while-a-shield-is-up-than-while-none-is",
			ShieldTrace.ActiveIntervalMs > 0 && ShieldTrace.ActiveIntervalMs < ShieldTrace.IdleIntervalMs);
		r.True("and-the-file-states-the-cadence-that-produced-it",
			ShieldTraceWriter.ActiveIntervalMs == ShieldTrace.ActiveIntervalMs
			&& ShieldTraceWriter.IdleIntervalMs == ShieldTrace.IdleIntervalMs
			&& ShieldTraceWriter.Method == "sampled-barrier/1"
			&& ShieldTraceWriter.SchemaVersion == "1.1");

		// ---- R99: the export section -------------------------------------------------------------------
		// This is the ONLY durable record of the timeline (the runtime log is deleted at every launch), so
		// its shape is what a future "the column missed some" report gets checked against. The identity
		// `absorbed == sum(absorbs.amount)` is what makes the file worth believing.
		ShieldTrace exp = new ShieldTrace();
		exp.Add(1.97, 0, false, true);
		exp.Add(19.57, 14967, true, true);
		exp.Add(20.97, 12467, true, true);
		var rows = new List<ShieldTraceRow>
		{
			new ShieldTraceRow { Key = 10, Name = "[闇惑]モネモネ", Trace = exp },
			null,
		};
		// R99a: the party is bigger than the list of units that produced a reading. Naming the ones the
		// sampler could not read is what keeps "7 rows of a 10-unit party" from reading as "3 units had no
		// shield" -- MEASURED 2026-10-11 (1.7.50): 紫の幽霊 / 大いなる クトゥルフ / 邪悪なる死のカラス are
		// not `Character`s and `BattleObject` has no `Barrier`, so no route can read them.
		var blind = new List<ShieldBlindRow>
		{
			new ShieldBlindRow { Key = 11, Name = "紫の幽霊", Kind = "P" },
		};
		var sb = new StringBuilder();
		ShieldTraceWriter.AppendJson(sb, rows, 3, blind);
		string js = sb.ToString();
		r.True("the-section-states-its-provenance-and-cadence",
			js.StartsWith("{\"schemaVersion\":\"1.1\",\"method\":\"sampled-barrier/1\"")
			&& js.Contains("\"activeIntervalMs\":" + ShieldTrace.ActiveIntervalMs)
			&& js.Contains("\"idleIntervalMs\":" + ShieldTrace.IdleIntervalMs));
		r.True("the-party-size-is-stated-beside-the-unit-list",
			js.Contains("\"sampledUnits\":3"));
		r.True("one-unit-is-written-with-its-counters-and-its-drops",
			js.Contains("\"key\":10") && js.Contains("\"name\":\"[闇惑]モネモネ\"")
			&& js.Contains("\"samples\":3") && js.Contains("\"unreadable\":0") && js.Contains("\"dropped\":0")
			&& js.Contains("\"everActive\":true") && js.Contains("\"peak\":14967")
			&& js.Contains("\"lastActive\":true") && js.Contains("\"lastLife\":12467")
			&& js.Contains("\"absorbed\":2500")
			&& js.Contains("{\"t\":20.97,\"amount\":2500,\"kind\":\"absorbed\",\"gap\":1.40}"));
		r.True("a-unit-that-could-not-be-read-is-named-not-omitted",
			js.Contains("\"blindUnits\":[{\"key\":11,\"name\":\"紫の幽霊\",\"kind\":\"P\"}]"));
		r.True("a-null-row-is-skipped-rather-than-emitted-as-a-hole",
			js.IndexOf("null") < 0 && js.EndsWith("]}"));
		// An empty list is a STATEMENT -- the sampler ran and saw no shield -- not a missing key.
		var sb2 = new StringBuilder();
		ShieldTraceWriter.AppendJson(sb2, new List<ShieldTraceRow>(), 0, null);
		r.Str("an-empty-section-says-so-instead-of-disappearing", sb2.ToString(),
			"{\"schemaVersion\":\"1.1\",\"method\":\"sampled-barrier/1\",\"activeIntervalMs\":"
			+ ShieldTrace.ActiveIntervalMs + ",\"idleIntervalMs\":" + ShieldTrace.IdleIntervalMs
			+ ",\"sampledUnits\":0,\"units\":[],\"blindUnits\":[]}");

		// ---- R100: the block is the TIMELINE, and the rises are half of it -------------------------------
		// The page printed only the drops, so a shield that was granted at t=2.9 s and first hit at t=78.6 s
		// read as a shield that had existed for the last 21 s. The rises were always in the samples; they are
		// now kept (ShieldTrace.Grants) and the block prints the merged order.
		r.Group("ui/shield-timeline");
		r.True("a-rise-is-recorded-as-a-grant-beside-the-drops",
			drain.Grants.Count == 1 && drain.Grants[0].T == 19.57 && drain.Grants[0].Life == 14967
			&& drain.Grants[0].GapSeconds > 17.5 && drain.Grants[0].GapSeconds < 17.7   // since the 1.97 s off reading
			&& drain.Absorbs.Count == 2);
		r.True("an-initial-off-reading-is-not-a-grant",
			offFirst.Grants.Count == 0 && expired.Grants.Count == 1);
		r.True("a-top-up-while-the-shield-is-up-is-a-second-grant",
			refresh.Grants.Count == 2 && refresh.Grants[0].T == 24.43 && refresh.Grants[1].T == 29.27
			&& refresh.Absorbs.Count == 1);
		r.True("an-unreadable-reading-is-neither-a-grant-nor-a-drop",
			unreadable.Grants.Count == 1 && unreadable.Grants[0].Life == 100 && unreadable.Absorbs.Count == 0);
		r.True("the-grant-list-is-bounded-by-the-same-sample-cap",
			capped.Grants.Count == ShieldTrace.MaxSamples && capped.Dropped == 3);

		// MEASURED 2026-10-11 (quest 411001, plugin 1.7.51) -- メアリー's barrier exactly as the runtime log's
		// [BARPROBE] rows read it: five rises and five falls. This is the shape the page got wrong.
		ShieldTrace mary = new ShieldTrace();
		mary.Add(2.87, 11985, true, true);
		mary.Add(19.53, 18975, true, true);
		mary.Add(29.43, 19065, true, true);
		mary.Add(72.40, 19455, true, true);
		mary.Add(78.73, 13955, true, true);
		mary.Add(82.10, 6955, true, true);
		mary.Add(82.40, 19542, true, true);
		mary.Add(88.73, 12542, true, true);
		mary.Add(92.00, 5542, true, true);
		mary.Add(99.23, 0, false, true);
		List<DetailPerspective.ShieldRow> tl = DetailPerspective.ShieldRows(mary.Grants, mary.Absorbs, true);
		r.True("the-measured-battle-really-is-five-grants-and-five-absorbs",
			mary.Grants.Count == 5 && mary.Absorbs.Count == 5
			&& mary.Grants[0].GapSeconds == 0.0);         // her very first sample IS the grant
		r.True("the-block-merges-both-lists-in-time-order",
			tl.Count == 10 && tl[0].IsGrant && tl[0].T == 2.87
			&& tl[3].IsGrant && tl[3].T == 72.40
			&& !tl[4].IsGrant && tl[4].T == 78.73 && tl[4].Amount == 5500
			&& tl[6].IsGrant && tl[6].T == 82.40
			&& !tl[8].IsGrant && tl[8].T == 92.00 && tl[8].Amount == 7000
			&& !tl[9].IsGrant && tl[9].Ended);
		r.True("a-grant-row-carries-the-untouched-stretch-that-follows-it",
			tl[2].IsGrant && tl[2].Life == 19065 && tl[2].IdleSeconds > 42.9 && tl[2].IdleSeconds < 43.0
			&& tl[0].IdleSeconds > 16.6 && tl[0].IdleSeconds < 16.7
			&& tl[6].IdleSeconds > 6.3 && tl[6].IdleSeconds < 6.4
			&& tl[9].IdleSeconds == 0.0);
		r.True("a-drop-row-never-carries-the-idle-annotation",
			!tl[4].IsGrant && tl[4].IdleSeconds == 0.0 && !tl[8].IsGrant && tl[8].IdleSeconds == 0.0);
		List<DetailPerspective.ShieldRow> gated = DetailPerspective.ShieldRows(mary.Grants, mary.Absorbs, false);
		bool anyIdle = false;
		for (int i = 0; i < gated.Count; i++) if (gated[i].IdleSeconds != 0.0) anyIdle = true;
		r.True("a-failed-reading-anywhere-in-the-battle-suppresses-every-idle-annotation",
			gated.Count == tl.Count && !anyIdle);
		// A grant and a drop in the SAME sample step: the value has to be on the page before the hit that
		// spends it, so the merge takes the grant first.
		ShieldTrace tie = new ShieldTrace();
		tie.Add(10.0, 5000, true, true);
		tie.Add(10.0, 3000, true, true);
		List<DetailPerspective.ShieldRow> tieRows = DetailPerspective.ShieldRows(tie.Grants, tie.Absorbs, true);
		r.True("a-grant-and-a-drop-at-the-same-instant-put-the-grant-first",
			tieRows.Count == 2 && tieRows[0].IsGrant && tieRows[0].Life == 5000
			&& !tieRows[1].IsGrant && tieRows[1].Amount == 2000);
		r.True("the-block-is-shown-for-a-shield-that-was-granted-and-never-hit",
			!DetailPerspective.ShieldBlockVisible(0, 0)
			&& DetailPerspective.ShieldBlockVisible(1, 0)
			&& DetailPerspective.ShieldBlockVisible(0, 1)
			&& DetailPerspective.ShieldBlockVisible(3, 2));
		r.True("an-empty-timeline-is-no-rows-and-no-block",
			DetailPerspective.ShieldRows(empty.Grants, empty.Absorbs, true).Count == 0
			&& !DetailPerspective.ShieldBlockVisible(empty.Grants.Count, empty.Absorbs.Count));
		r.True("the-merged-timeline-is-bounded-by-the-same-cap",
			DetailPerspective.AbsorbRowsToShow(tl.Count) == 10);
		r.Str("a-grant-row-prints-the-value-and-the-stretch-that-follows",
			DetailPerspective.ShieldGrantLine(3, "29.4s", 19065, 43.2),
			"29.4s  3. 护盾 授予 19,065   此后 43.2s 无变化   (来源不可读)");
		r.Str("a-grant-row-with-nothing-after-it-prints-no-stretch",
			DetailPerspective.ShieldGrantLine(1, "2.9s", 11985, 0.0),
			"2.9s  1. 护盾 授予 11,985   (来源不可读)");
		// R105: the change INSTANT leads every row. Grants and drops share one block, so a reader scans the
		// left edge for "when"; an ordinal first ("1. "/"10. ") pushed the times out of line by a character
		// width. Pinned separately from the full strings above so a reorder is a named failure, not a diff.
		string gRow = DetailPerspective.ShieldGrantLine(10, "2.9s", 11985, 0.0);
		string aRow = DetailPerspective.AbsorbLine(10, "20.9s", 2500, false, 12467);
		r.True("the-change-time-leads-the-row",
			gRow.StartsWith("2.9s") && aRow.StartsWith("20.9s")
			&& gRow.IndexOf("2.9s") < gRow.IndexOf("10.")
			&& aRow.IndexOf("20.9s") < aRow.IndexOf("10."));
	}
}
