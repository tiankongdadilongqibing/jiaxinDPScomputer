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
/// or before this instant", which is exactly what a per-hit row wants to print.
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

	private readonly List<Sample> _samples = new List<Sample>();
	private readonly List<ShieldAbsorb> _absorbs = new List<ShieldAbsorb>();

	// The previous reading, kept for the drop/rise comparison. `LastLife`/`LastActive` below are the LATEST
	// reading and answer a different question, so both are kept rather than derived from one another.
	private bool _have;
	private double _prevT;
	private int _prevLife;
	private bool _prevActive;
	private bool _prevReadable;

	public int Count { get { return _samples.Count; } }

	/// <summary>Samples the cap refused. Non-zero means the trace is a LOWER bound, not the whole story.</summary>
	public int Dropped { get; private set; }

	/// <summary>Did this unit ever carry an ACTIVE, READABLE barrier in this battle?</summary>
	public bool EverActive { get; private set; }

	/// <summary>Highest value ever observed while the shield was ACTIVE (0 when it never was).</summary>
	public int Peak { get; private set; }

	/// <summary>The most recent READABLE value, active or not. Unreadable samples never move it, because
	/// "the barrier read back as nothing" and "the barrier could not be read" must not look the same.</summary>
	public int LastLife { get; private set; }

	public bool LastActive { get; private set; }

	public bool Any { get { return _samples.Count > 0; } }

	/// <summary>Every observed drop, in time order -- the hits the shield ate, which no event carries.
	/// Bounded by <see cref="MaxSamples"/>: a drop needs a sample to be seen, so this list cannot outgrow the
	/// sample list and needs no cap of its own; <see cref="Dropped"/> bounds both at once.</summary>
	public IReadOnlyList<ShieldAbsorb> Absorbs { get { return _absorbs; } }

	/// <summary>Sum of every observed drop. Under-reports only when <see cref="Dropped"/> is non-zero.</summary>
	public int AbsorbedTotal { get; private set; }

	/// <summary>Record one observation. Callers pass ONLY changed readings (see the registry), so the list
	/// stays a timeline of changes rather than a frame dump.</summary>
	public void Add(double t, int life, bool active, bool readable)
	{
		if (_samples.Count >= MaxSamples) { Dropped++; return; }

		// R95: a DROP in an ACTIVE shield's value is the only trace a fully-absorbed attack leaves (see the
		// class note), so the hit is recorded here. A RISE is a re-grant, never a hit. Both sides of the
		// comparison must be READABLE: an unreadable reading arrives as a placeholder 0 and must not be
		// turned into an absorption of the whole shield.
		if (_have && _prevReadable && readable && _prevActive && _prevLife > life)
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
		_prevReadable = readable;

		LastActive = active;
		if (readable) LastLife = life;
		if (active && readable)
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
