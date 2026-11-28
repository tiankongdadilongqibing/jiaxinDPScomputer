using System.Text;
using UnityEngine;

namespace DpsMeter;

/// <summary>
/// Critical-hit and attribute-advantage observation.
/// DamageCalculater.GetFlyTextNumberSizeForAttack receives exactly the two factors the damage
/// chain cannot read from stats (attribute rate and whether the hit crit), so they are captured
/// here and matched to the calc by target + time (best effort, see Plugin.TryPatchCritProbe).
/// </summary>
public static partial class CompositionProbe
{
	// ---- critical / attribute-rate observation (see Probe.CalcFlyTextSizeHook & CalcCheckProbHook) ----
	private static BattleObject _critBlocker;
	private static double _critT = -1.0;
	private static bool _critFlag;
	private static float _critAttrRate = 1f;
	private static bool _critHasFlag;
	private static bool _critDefGreater;

	// 1.7.65: synchronous ActDamageAction crit stack. IL2CPP inlines GetFlyTextNumberSizeForAttack inside
	// ActDamageAction, so the fly-text hook never fires; instead ActDamageAction calls
	// GameRandom.CheckProbability(effectiveCritRate) BEFORE BattleObject.Damage. Capturing that result on
	// an ActDamageAction stack gives 100% synchronous, zero-lag crit observation for every damage event.
	private const int MaxActDepth = 8;
	private static int _actDepth;
	private static readonly BattleObject[] _actBlockers = new BattleObject[MaxActDepth];
	private static readonly byte[] _actCrits = new byte[MaxActDepth];

	internal static bool InActDamage => _actDepth > 0;

	public static void BeginActDamage(DamageCalculater calc, BattleObject blocker)
	{
		try
		{
			if (_actDepth < MaxActDepth)
			{
				_actBlockers[_actDepth] = blocker;
				// Default 1 = observed NOT crit (if m_isIgnoreCritical is true or critRate <= 0,
				// CheckProbability is skipped and the hit is guaranteed non-crit).
				_actCrits[_actDepth] = 1;
			}
			_actDepth++;
		}
		catch { }
	}

	public static void NoteActCritProb(int probability, bool isCritical)
	{
		try
		{
			if (_actDepth <= 0) return;
			int idx = _actDepth - 1;
			byte obs = isCritical ? (byte)2 : (byte)1;
			if (idx < MaxActDepth)
			{
				_actCrits[idx] = obs;
				_critBlocker = _actBlockers[idx];
			}
			_critT = Now();
			_critFlag = isCritical;
			_critAttrRate = 1f;
			_critDefGreater = false;
			_critHasFlag = true;
		}
		catch { }
	}

	public static void EndActDamage()
	{
		try
		{
			if (_actDepth > 0)
			{
				_actDepth--;
				if (_actDepth < MaxActDepth)
				{
					_actBlockers[_actDepth] = null;
					_actCrits[_actDepth] = 0;
				}
			}
		}
		catch { }
	}

	/// <summary>1.7.65: synchronous crit observation for the hit currently inside ActDamageAction ->
	/// BattleObject.Damage, falling back to the time-windowed ObservedCrit.</summary>
	internal static byte CurrentActCrit(BattleObject blocker)
	{
		try
		{
			if (_actDepth > 0 && !GameRef.IsNull(blocker))
			{
				int top = _actDepth - 1;
				if (top >= MaxActDepth) top = MaxActDepth - 1;
				for (int i = top; i >= 0; i--)
				{
					if (_actCrits[i] != 0 && GameRef.Same(_actBlockers[i], blocker))
						return _actCrits[i];
				}
			}
		}
		catch { }
		return ObservedCrit(blocker);
	}

	/// <summary>
	/// Record the crit/attribute flags that DamageCalculater passes to the fly-text sizing call.
	/// Best effort: these flags are only usable when that call happens for the same target around
	/// the same time as the damage calc.
	/// </summary>
	public static void NoteCrit(DamageCalculater calc, float attributeRate, bool isCritical, bool defenseGreater)
	{
		try
		{
			_critBlocker = null;
			try { _critBlocker = calc.m_blocker; } catch { }
			_critT = Now();
			_critFlag = isCritical;
			_critAttrRate = attributeRate;
			_critDefGreater = defenseGreater;
			_critHasFlag = true;
		}
		catch { }
	}

	private static double Now()
	{
		try { return (Aggregator.Session != null) ? Aggregator.Session.ActiveSeconds : 0.0; }
		catch { return 0.0; }
	}

	/// <summary>
	/// 1.5.0 (A3): the game's OWN crit flag for this target, as a tri-state --
	/// 0 = not observed, 1 = observed NOT a crit, 2 = observed crit.
	///
	/// This is the single predicate behind both the display and the exported data: "the game said no" and
	/// "we never saw the flag" are different facts, and before 1.5.0 only the display consumed this signal
	/// at all (the per-hit `crit` field came from a channel with no producer, so it was a constant false
	/// in all 570,078 events of the 768-export corpus while this flag sat unread).
	/// </summary>
	internal static byte ObservedCrit(BattleObject blocker)
	{
		try
		{
			if (!_critHasFlag) return 0;
			if (GameRef.IsNull(blocker)) return 0;
			if (!GameRef.Same(_critBlocker, blocker)) return 0;
			double dt = Now() - _critT;
			// RF3c: the two bounds are named, and the upper one IS the clock's frame-delta bound.
			if (!CompositionTolerancePolicy.CritDeltaUsable(dt)) return 0;
			return _critFlag ? (byte)2 : (byte)1;
		}
		catch { return 0; }
	}

	/// <summary>Crit/attribute text for this calc's target, when the flags were observed in time.
	/// Reads <see cref="ObservedCrit"/> so the line and the data can never disagree.</summary>
	private static string CritText(BattleObject blocker)
	{
		try
		{
			byte oc = ObservedCrit(blocker);
			if (oc == 0) return "";
			var sb = new StringBuilder(40);
			sb.Append(oc == 2 ? "会心:是" : "会心:否");
			if (_critAttrRate > 1.001f) sb.Append(" · 属性倍率 ×").Append(_critAttrRate.ToString("F2"));
			if (_critDefGreater) sb.Append(" · 防御>攻击(保底伤害)");
			return sb.ToString();
		}
		catch { return ""; }
	}
}
