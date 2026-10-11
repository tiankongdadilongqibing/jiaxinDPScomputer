using System.Collections.Generic;

namespace DpsMeter;

/// <summary>How an observed shield drop was produced. The distinction is not cosmetic: a drop that leaves
/// the shield UP is unambiguously an absorbed hit, while a drop that turns the shield OFF in the same step
/// cannot be told apart from the shield simply expiring -- so it is FLAGGED rather than asserted.</summary>
internal enum AbsorbKind
{
	/// <summary>The shield stayed up and its value fell: the hit was absorbed.</summary>
	Absorbed,

	/// <summary>The shield went off in the same step. Indistinguishable from an expiry.</summary>
	Ended,
}

/// <summary>One observed shield drop, i.e. one attack the shield ate.</summary>
internal struct ShieldAbsorb
{
	/// <summary>Battle-clock time of the SAMPLE that showed the drop (the hit itself happened between the
	/// previous sample and this one, i.e. within <see cref="GapSeconds"/>).</summary>
	public double T;

	/// <summary>The measured drop, `previous life - new life`. Exact as a total; when two attacks land
	/// inside one sample interval they merge into one record.</summary>
	public int Amount;

	public AbsorbKind Kind;

	/// <summary>Time since the previous sample -- how sharp this observation is.</summary>
	public double GapSeconds;
}

/// <summary>R100: one observed shield RISE -- the unit gained a shield, or had it topped up.
///
/// WHY THE RISES ARE KEPT AT ALL. The block that prints this timeline used to print only the DROPS, so a
/// shield that was granted early and first hit late looked exactly like a shield with no records: MEASURED
/// 2026-10-11 (quest 411001, plugin 1.7.51) メアリー's ten samples were five rises (11,985 -> 18,975 ->
/// 19,065 -> 19,455 -> 19,542) and five drops, her shield sat at 19,065 s from t=29.4 s to t=72.4 s, and the
/// page showed five rows all after t=78.6 s. The rises make the timeline readable as a timeline.</summary>
internal struct ShieldGrant
{
	/// <summary>Battle-clock time of the SAMPLE that showed the rise.</summary>
	public double T;

	/// <summary>The value AFTER the rise (a grant worth 0 is a reading: the shield is up but spent).</summary>
	public int Life;

	/// <summary>Time since the previous sample -- 0 on a unit's first observation, where there is none.</summary>
	public double GapSeconds;
}

/// <summary>
/// R94/R95: ONE unit's バリア (shield) timeline for ONE battle -- the samples `Runtime/ShieldTraceRegistry`
/// takes while the fight runs, and the lookups the F6 承伤明细 page reads at render time.
///
/// WHY IT EXISTS. MEASURED 2026-10-10 (quest 411001, plugin 1.7.43): `Character.Barrier.mLife` is the
/// REMAINING shield value. It appears team-wide at one instant (three units all become 14967 at t=19.57),
/// then drains (`14967 -> 12467 -> 9967`), and ends at `act=off` when it reaches 0.
///
/// WHY IT MUST BE SAMPLED AND NOT DERIVED FROM EVENTS. The same measurement proved the drain is INVISIBLE to
/// the damage pipeline: our side recorded only 3 hits (22,597 total) in that battle while the shields
/// drained far past that, because a shield that nullifies an attack stops it before `BattleObject.Damage`
/// is ever called on the character (`[ABSPROBE] sum ... active=0`). Re-checked for R95: within +-0.6 s of
/// every one of the ten measured drains there is not a single event that names the shielded unit -- only our
/// units hitting ショゴス. The ONLY trace a fully-absorbed attack leaves is therefore the drop itself, which
/// is what <see cref="Absorbs"/> records.
///
/// SAMPLES ARE STORED ONLY ON CHANGE (the registry compares), so a 120 s battle costs a handful of rows per
/// unit instead of 600. <see cref="LifeAt"/> is therefore "the last value the shield was OBSERVED to have at
/// or before this instant", which is exactly what a per-hit row wants to print. R100: the RISES are kept as
/// well (<see cref="Grants"/>), because "the shield was up for 76 s before anything hit it" is a fact the
/// drop list alone cannot show.
///
/// Pure on purpose (no Unity, no IL2CPP, no Plugin): the behaviour suite compiles and executes it, so the
/// "no sample yet" / "shield was off" / "value changed" / "cap reached" / "drop vs rise" cases are checked
/// rather than commented.
/// </summary>
internal sealed class ShieldTrace
{
	private struct Sample
	{
		internal double T;
		internal int Life;
		internal bool Active;
	}

	/// <summary>Row cap. A shield that changes every frame cannot grow this without bound; refused samples
	/// are counted in <see cref="Dropped"/> so a bounded trace can never be mistaken for a quiet one -- the
	/// same rule the `[ABSPROBE]` / `[BARPROBE]` summary lines follow.</summary>
	public const int MaxSamples = 512;

	/// <summary>R99: the sampler's cadence while NO ally is carrying a shield. Nothing can change value, so
	/// this only has to be fast enough to notice a GRANT -- which is a rise, never a hit.</summary>
	public const int IdleIntervalMs = 200;

	/// <summary>
	/// R99: the sampler's cadence while at least one ally's shield IS up.
	///
	/// WHY THE OLD SINGLE 200 ms CADENCE UNDER-REPORTED. Only CHANGES are stored, so the cadence does not
	/// change how many samples exist -- it changes how many hits fit inside one sample, and a drop that
	/// lands in the same interval as the previous one is merged into a single row. MEASURED on the live
	/// game (quest 401001, plugin 1.7.49): the boss's multi-hit attack lands on each of three units at
	/// t=66.70 / 66.90 / 67.07 / 67.20 -- a ~0.17-0.20 s cadence, i.e. THE SAME ORDER as the 200 ms
	/// sampler, so consecutive absorbed hits were routinely merged. Worse, a shield drained to 0 and
	/// RE-GRANTED inside one interval nets out as a RISE, which is never a hit: that absorption was lost
	/// outright, not merely merged.
	///
	/// 50 ms resolves anything the game can do to a shield one hit at a time (three samples per measured
	/// gap) and costs a read per ally per 50 ms only while a shield is actually up. The sample COUNT does
	/// not grow with the cadence: a shield changes when it is hit or granted, not when it is looked at.
	/// </summary>
	public const int ActiveIntervalMs = 50;

	private readonly List<Sample> _samples = new List<Sample>();
	private readonly List<ShieldAbsorb> _absorbs = new List<ShieldAbsorb>();
	private readonly List<ShieldGrant> _grants = new List<ShieldGrant>();

	// The previous reading, kept for the drop/rise comparison. `LastLife`/`LastActive` below are the LATEST
	// reading and answer a different question, so both are kept rather than derived from one another.
	private bool _have;
	private double _prevT;
	private int _prevLife;
	private bool _prevActive;

	public int Count { get { return _samples.Count; } }

	/// <summary>Samples the cap refused. Non-zero means the trace is a LOWER bound, not the whole story.</summary>
	public int Dropped { get; private set; }

	/// <summary>R99: readings that came back UNREADABLE (the barrier could not be read at all). They are NOT
	/// observations and are not stored (see <see cref="Add"/>), so they neither break the timeline nor move
	/// the drop baseline -- but they are counted, because a gap the sampler could not see is a gap the
	/// reader must be able to see.</summary>
	public int Unreadable { get; private set; }

	/// <summary>Did this unit ever carry an ACTIVE, READABLE barrier in this battle?</summary>
	public bool EverActive { get; private set; }

	/// <summary>Highest value ever observed while the shield was ACTIVE (0 when it never was).</summary>
	public int Peak { get; private set; }

	/// <summary>The most recent value read. Only readable readings ever reach it (an unreadable one is not
	/// stored at all, see <see cref="Add"/>), so it is always a measurement.</summary>
	public int LastLife { get; private set; }

	public bool LastActive { get; private set; }

	public bool Any { get { return _samples.Count > 0; } }

	/// <summary>Every observed drop, in time order -- the hits the shield ate, which no event carries.
	/// Bounded by <see cref="MaxSamples"/>: a drop needs a sample to be seen, so this list cannot outgrow the
	/// sample list and needs no cap of its own; <see cref="Dropped"/> bounds both at once.</summary>
	public IReadOnlyList<ShieldAbsorb> Absorbs { get { return _absorbs; } }

	/// <summary>Sum of every observed drop. Under-reports only when <see cref="Dropped"/> is non-zero.</summary>
	public int AbsorbedTotal { get; private set; }

	/// <summary>R100: every observed RISE, in time order -- "the shield was granted (or topped up) here".
	/// The page prints these beside <see cref="Absorbs"/> so a shield that stood untouched for a minute does
	/// not read as a unit with no shield records. Bounded by <see cref="MaxSamples"/> for the same reason the
	/// absorbs are: a rise needs a stored sample to be seen.</summary>
	public IReadOnlyList<ShieldGrant> Grants { get { return _grants; } }

	/// <summary>Record one observation. Callers pass ONLY changed readings (see the registry), so the list
	/// stays a timeline of changes rather than a frame dump.
	///
	/// R99: an UNREADABLE reading is NOT an observation. It used to be appended as a placeholder
	/// (active=false, life=0), which did two kinds of damage: <see cref="LifeAt"/> then answered "no shield"
	/// for that instant and everything up to the next active sample, and -- worse -- the placeholder became
	/// the baseline, so the NEXT genuine drop failed the `_prevActive` test and was dropped on the floor.
	/// MEASURED shape of that loss: `10000 (active) -> read fails -> 7500 (active)` booked NOTHING, while
	/// the shield really had absorbed 2,500. The reading is counted instead, and the baseline stays on the
	/// last reading that was actually read.
	/// </summary>
	public void Add(double t, int life, bool active, bool readable)
	{
		if (!readable)
		{
			Unreadable++;
			return;
		}
		if (_samples.Count >= MaxSamples) { Dropped++; return; }

		// R100: a RISE (or the shield appearing at all) is a GRANT, recorded beside the drops. The block
		// prints both, because the drop list alone made a shield that stood untouched for 76 s look like a
		// unit with no shield records at all (see the ShieldGrant note for the measurement).
		if (active && (!_have || !_prevActive || life > _prevLife))
		{
			ShieldGrant g;
			g.T = t;
			g.Life = life;
			g.GapSeconds = _have ? t - _prevT : 0.0;
			_grants.Add(g);
		}

		// R95: a DROP in an ACTIVE shield's value is the only trace a fully-absorbed attack leaves (see the
		// class note), so the hit is recorded here. A RISE is a re-grant, never a hit. Every reading past the
		// guard above IS readable, so both sides of this comparison are measured values -- that is exactly
		// what R99 made true, by refusing to let a failed read stand in for a reading.
		if (_have && _prevActive && _prevLife > life)
		{
			ShieldAbsorb a;
			a.T = t;
			a.Amount = _prevLife - life;
			a.Kind = active ? AbsorbKind.Absorbed : AbsorbKind.Ended;
			a.GapSeconds = t - _prevT;
			_absorbs.Add(a);
			AbsorbedTotal += a.Amount;
		}

		Sample s;
		s.T = t;
		s.Life = life;
		s.Active = active;
		_samples.Add(s);

		_have = true;
		_prevT = t;
		_prevLife = life;
		_prevActive = active;

		LastActive = active;
		LastLife = life;
		if (active)
		{
			EverActive = true;
			if (life > Peak) Peak = life;
		}
	}

	/// <summary>
	/// The remaining shield at <paramref name="t"/>: the newest sample at or before it that was ACTIVE.
	/// Returns null when there is no such sample, so "no shield at that moment" and "a shield worth 0" stay
	/// distinguishable (the same distinction `AbsorbProbe` draws between an unreadable barrier and one that
	/// absorbed 0).
	///
	/// Binary search because samples are appended in battle-clock order and the page calls this once per
	/// rendered row, every frame.
	/// </summary>
	public int? LifeAt(double t)
	{
		int lo = 0, hi = _samples.Count - 1, found = -1;
		while (lo <= hi)
		{
			int mid = lo + ((hi - lo) >> 1);
			if (_samples[mid].T <= t) { found = mid; lo = mid + 1; }
			else hi = mid - 1;
		}
		if (found < 0) return null;
		Sample s = _samples[found];
		if (!s.Active) return null;
		return s.Life;
	}
}
