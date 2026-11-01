using System.Collections.Generic;

namespace DpsMeter;

/// <summary>R103: one observed CHANGE of a unit's max HP (`BattleObject.MaxLife`), sampled by
/// `Runtime/HpTraceRegistry`.
///
/// WHY IT MUST BE SAMPLED. MEASURED 2026-10-16 (quest 9999): モネモネ grants 耐久 (max HP) +40% then +80%
/// to her allies mid-battle, and NOTHING in the damage/heal event stream records it -- the plugin already
/// reads `Life`/`MaxLife` every second to publish `hpPct`, but threw the max away. The F6 承伤明细 page is
/// therefore blind to the single thing that explains a character's HP% jumping up between two hits.</summary>
internal struct HpChange
{
	/// <summary>Battle-clock time of the SAMPLE that showed the change (the change itself happened between
	/// the previous sample and this one).</summary>
	public double T;

	public int OldMax;
	public int NewMax;

	/// <summary>Signed change, `NewMax - OldMax` (a max-HP DECREASE is a real, reportable change too).</summary>
	public int Delta { get { return NewMax - OldMax; } }
}

/// <summary>
/// R103: ONE unit's max-HP timeline for ONE battle -- the samples `Runtime/HpTraceRegistry` takes while the
/// fight runs, and the lookups the F6 承伤明细 page reads at render time.
///
/// SAMPLES ARE STORED ONLY ON CHANGE (the registry compares), so a 20 s battle costs a handful of rows per
/// unit instead of 100. <see cref="MaxAt"/> is therefore "the last max the unit was OBSERVED to have at or
/// before this instant".
///
/// Pure on purpose (no Unity, no IL2CPP, no Plugin): the behaviour suite compiles and executes it, so the
/// "no sample yet" / "value unchanged" / "value changed" / "cap reached" / "unreadable" cases are checked
/// rather than commented.</summary>
internal sealed class HpTrace
{
	/// <summary>Row cap. A max that changes every frame cannot grow this without bound; refused changes are
	/// counted in <see cref="Dropped"/> so a bounded trace can never be mistaken for a quiet one.</summary>
	public const int MaxChanges = 256;

	/// <summary>The sampler cadence the trace's contract states (`Runtime/HpTraceRegistry` obeys it). It
	/// lives here, not on the registry, so the export writer can name it without the registry (which touches
	/// the game surface) being compiled into the behaviour suite.</summary>
	public const int IntervalMs = 200;

	private readonly List<HpChange> _changes = new List<HpChange>();
	private int _lastMax = int.MinValue;

	/// <summary>Changes refused because the cap was reached.</summary>
	public int Dropped;

	/// <summary>Readings that failed (the max could not be read). A failed read is not a change.</summary>
	public int Unreadable;

	public IReadOnlyList<HpChange> Changes { get { return _changes; } }

	public int ChangeCount { get { return _changes.Count; } }

	/// <summary>True once at least one readable sample has established the baseline.</summary>
	public bool HasBaseline { get { return _lastMax != int.MinValue; } }

	/// <summary>The latest observed max (0 when nothing readable was ever seen).</summary>
	public int LastMax { get { return _lastMax == int.MinValue ? 0 : _lastMax; } }

	/// <summary>The first observed max (the baseline before any change).</summary>
	public int FirstMax
	{
		get
		{
			if (_changes.Count > 0) return _changes[0].OldMax;
			return _lastMax == int.MinValue ? 0 : _lastMax;
		}
	}

	/// <summary>
	/// Feed one reading. The FIRST readable reading only establishes the baseline -- it is not a change (the
	/// unit always "had" a max; we simply started looking). An unreadable reading is counted, never compared
	/// (a failed read is not evidence that the value changed, and must not become the next baseline).
	/// </summary>
	public void Add(double t, int max, bool readable)
	{
		if (!readable) { Unreadable++; return; }
		if (_lastMax == int.MinValue) { _lastMax = max; return; }
		if (max == _lastMax) return;
		if (_changes.Count >= MaxChanges) { Dropped++; _lastMax = max; return; }
		_changes.Add(new HpChange { T = t, OldMax = _lastMax, NewMax = max });
		_lastMax = max;
	}

	/// <summary>The max HP observed at or before `t` (0 when nothing was ever read).</summary>
	public int MaxAt(double t)
	{
		if (_lastMax == int.MinValue) return 0;
		if (_changes.Count == 0) return _lastMax;
		int m = _changes[0].OldMax;
		for (int i = 0; i < _changes.Count; i++)
		{
			if (_changes[i].T <= t) m = _changes[i].NewMax;
			else break;
		}
		return m;
	}
}

/// <summary>R103: the per-unit row the export writes (`Output/HpTraceWriter`), keyed by `ActorStats.Key`
/// so two same-named units stay apart.</summary>
internal sealed class HpTraceRow
{
	public int Key;
	public string Name = "";
	public HpTrace Trace;
}
