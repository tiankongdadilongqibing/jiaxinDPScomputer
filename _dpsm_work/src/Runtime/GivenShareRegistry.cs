using System.Collections.Generic;
using Il2CppInterop.Runtime;
using Il2CppInterop.Runtime.InteropTypes.Arrays;

namespace DpsMeter;

/// <summary>R102 (步骤 C): the same-team `1060 伤害代偿` tier, cached per TEAM.
///
/// WHY a cache: the carrier is an ALLY, so "which substitution tier is in force" is a property of the team at
/// a moment, not of one victim -- and finding it needs a GLOBAL object find (`Resources.FindObjectsOfTypeAll`)
/// plus an ability walk per unit, which the per-hit chain must not pay on every hit. The over-skill that
/// selects the tier toggles on a seconds scale, so a short re-scan cadence (every N hits) is plenty.
///
/// FAIL-OPEN: any failure yields tier 0 (no substitution). The policy turns tier 0 into factor 1.0, so an
/// unreadable scan can only ever leave the chain where it was, never invent a reduction.</summary>
internal static class GivenShareRegistry
{
	/// <summary>Re-scan the teams every this many victims; the tier changes slowly (an over-skill toggle).</summary>
	internal const int ScanEveryHits = 16;

	private static int _hits;
	private static bool _have;
	private static readonly Dictionary<int, int> _tierByTeam = new Dictionary<int, int>();

	/// <summary>Reads attempted / failed -- a silent 0 would look the same as "no carrier".</summary>
	internal static int Scans;
	internal static int Errors;
	internal static int TrackedScans;
	internal static int FallbackScans;

	/// <summary>The active substitution tier for the victim's team, or 0 when none is active / unreadable.
	/// The substitution is confined to the CITADEL (`kind == "C"`): MEASURED 2026-10-14 the tower's 1060
	/// reduces only the citadel's taken, and applying it to a player unit is a systematic over-reduction
	/// (see `GivenConditionPolicy.SubstitutionAppliesTo`). Anything else returns 0 = no change.</summary>
	internal static int TierFor(BattleObject victim)
	{
		try
		{
			int team;
			try { team = (int)victim.TeamType; } catch { return 0; }
			string kind;
			try { kind = CharacterInfo.KindLabel(victim); } catch { kind = null; }
			if (!GivenConditionPolicy.SubstitutionAppliesTo(kind)) return 0;
			_hits++;
			if (!_have || _hits >= ScanEveryHits) { _hits = 0; _have = true; Rescan(); }
			int tier;
			return _tierByTeam.TryGetValue(team, out tier) ? tier : 0;
		}
		catch { Errors++; return 0; }
	}

	/// <summary>Enumerate the battle's units and, per team, collect the `1060` entries' (param, active) and let
	/// the pure policy pick the tier. Never throws outwards; a failed scan leaves the previous tiers in place.
	/// Prefers the active session's tracked BattleObjects to avoid a global Unity object scan during combat,
	/// falling back to Resources.FindObjectsOfTypeAll only when no live tracked objects are available.</summary>
	private static void Rescan()
	{
		try
		{
			Scans++;
			var ps = new Dictionary<int, List<int>>();
			var ac = new Dictionary<int, List<bool>>();
			int scannedTracked = 0;
			BattleSession sess = Aggregator.Session;
			if (sess != null && sess.OrderedActors != null && sess.OrderedActors.Count > 0)
			{
				var actors = sess.OrderedActors;
				for (int i = 0; i < actors.Count; i++)
				{
					ActorStats a = actors[i];
					if (a == null || a.Source == null || GameRef.IsNull(a.Source)) continue;
					scannedTracked++;
					ScanUnit(a.Source, ps, ac);
				}
			}
			if (scannedTracked > 0)
			{
				TrackedScans++;
			}
			else
			{
				FallbackScans++;
				Il2CppReferenceArray<UnityEngine.Object> found =
					UnityEngine.Resources.FindObjectsOfTypeAll(Il2CppType.Of<BattleObject>());
				if (found == null) return;
				for (int i = 0; i < found.Length; i++)
				{
					try
					{
						BattleObject u = found[i] == null ? null : found[i].TryCast<BattleObject>();
						if (u == null || GameRef.IsNull(u)) continue;
						ScanUnit(u, ps, ac);
					}
					catch { Errors++; }
				}
			}
			foreach (var kv in ps)
			{
				int tier = GivenConditionPolicy.SubstitutionTier(kv.Value, ac[kv.Key]);
				_tierByTeam[kv.Key] = tier;
			}
		}
		catch { Errors++; }
	}

	private static void ScanUnit(BattleObject u, Dictionary<int, List<int>> ps, Dictionary<int, List<bool>> ac)
	{
		try
		{
			int team; try { team = (int)u.TeamType; } catch { return; }
			var abil = u.m_ability;
			if (abil == null) return;
			for (int j = 0; j < abil.Count; j++)
			{
				try
				{
					var ab = abil[j]; if (ab == null) continue;
					var d = ab.m_data; if (d == null) continue;
					var tl = d.m_talents; if (tl == null) continue;
					for (int k = 0; k < tl.Length; k++)
					{
						try
						{
							Talent tt = tl[k]; if (tt == null) continue;
							TalentData td = null; try { td = tt.m_talentData; } catch { }
							if (td == null) continue;
							int ty = 0; try { ty = (int)td.TalentType; } catch { }
							if (ty != 1060) continue;   // 1060 = 伤害代偿
							int p0 = 0; try { p0 = td.GetParam(0); } catch { }
							bool act = false;
							try { var ic = tt.m_triggerCondition; if (ic != null) act = ic.Check(u, new Il2CppSystem.Nullable<int>()); } catch { }
							List<int> lp; if (!ps.TryGetValue(team, out lp)) { lp = new List<int>(2); ps[team] = lp; }
							List<bool> la; if (!ac.TryGetValue(team, out la)) { la = new List<bool>(2); ac[team] = la; }
							lp.Add(p0); la.Add(act);
						}
						catch { Errors++; }
					}
				}
				catch { Errors++; }
			}
		}
		catch { Errors++; }
	}

	internal static void Reset()
	{
		_hits = 0; _have = false;
		_tierByTeam.Clear();
		Scans = 0; Errors = 0;
		TrackedScans = 0; FallbackScans = 0;
	}
}
