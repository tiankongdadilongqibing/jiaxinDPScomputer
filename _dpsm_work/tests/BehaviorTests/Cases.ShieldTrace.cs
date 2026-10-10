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
		r.Str("the-absorb-block-title-names-its-provenance-and-the-total",
			DetailPerspective.AbsorbBlockTitle(12, 38591),
			"—— 护盾吸收(采样推得;共 12 条 · 合计 38,591;来源不可读) ——");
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
			"1. 20.9s   护盾 -2,500   余 12,467   (来源不可读)");
		r.Str("a-drop-that-ended-the-shield-says-it-is-ambiguous",
			DetailPerspective.AbsorbLine(2, "58.9s", 2057, true, null),
			"2. 58.9s   护盾 -2,057   护盾结束(可能为吸收,也可能为到期)   (来源不可读)");
		r.Str("a-unit-whose-shield-ate-everything-is-not-a-quiet-unit",
			DetailPerspective.NoTakenLine(true, 4),
			"(该角色本场没有落地的受击事件;护盾吸收了 4 次,见下)");
		r.Str("a-unit-nothing-touched-keeps-the-old-sentence",
			DetailPerspective.NoTakenLine(false, 0), "(该角色本场没有受击事件)");
		r.Str("the-digest-adds-the-absorbed-total-when-there-is-one",
			DetailPerspective.ShieldSummary(true, 15534, false, 0, 5000),
			" · 护盾 峰值 15,534 · 末 0 · 吸收 5,000");
	}
}
