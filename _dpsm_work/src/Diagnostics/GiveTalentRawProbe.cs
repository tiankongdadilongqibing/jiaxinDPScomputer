using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// R102 diagnostic: dump the RAW entries of a victim's `m_giveTalentData` (the granted-talent list that
/// `CompositionProbe.GivenTalentDamage` folds into the victim side of the damage chain).
///
/// WHY IT EXISTS. 2026-10-12, battle_9999_20261012_*: the 城塞 (T.O.W.E.R.typeR) carries THREE 被伤害
/// entries (1006/30, 1006/60, 1006/90) and the chain multiplies all three (0.7 * 0.4 * 0.1 = 0.028), but
/// the game only honours two of them (0.7 * 0.1 = 0.07 -- excluding the -60% reproduces the game's damage
/// exactly, residual 1.000, on every hit of the main window; 0 of 171 城塞 hits across four battles match
/// the all-three product). The fold list says nothing about WHICH entry the game skips, because every entry
/// exposes only (type, param) and they differ only by param. This probe records the whole readable entry
/// -- including the fields the fold never looks at (`give`, `isDeleted`, the trigger TIMING, the range, the
/// AbilityTalent id, the activation counter, `Talent.IsGiven`) -- so the discriminator can be read off the
/// data instead of guessed at.
///
/// It is READ-ONLY and does not touch the chain arithmetic: the same read, at the same instant, kept beside
/// the folds so "which entry did the game skip" becomes answerable from one battle.
///
/// Fed from `CompositionProbe.BuildChainParts` (the production per-hit path), so the entries are read while
/// the victim object is alive -- the reason the fold itself is captured per hit rather than at export.
/// Bounded: at most <see cref="MaxCapturesPerVictim"/> reads per victim, <see cref="MaxVictims"/> victims,
/// <see cref="MaxVariantsPerVictim"/> distinct list-shapes per victim, <see cref="MaxEntriesPerVictim"/>
/// entries per read; every drop is counted so a truncated sample never looks like a short list.
/// </summary>
internal static class GiveTalentRawProbe
{
	internal const int MaxVictims = 48;
	internal const int MaxEntriesPerVictim = 16;
	// R102e: raised so a long-lived boss's WHOLE list evolution is captured -- the 城塞 flips its applied
	// set mid-battle, and the old 6-capture/4-variant bound stopped reading at t~5.9s.
	// R102k: a ~66s battle dropped 96 variants at the old 12/64 bound (the chk timeline was truncated), so
	// raise again -- the reads are cheap (a short list) and every drop is still counted.
	internal const int MaxVariantsPerVictim = 32;
	internal const int MaxCapturesPerVictim = 160;
	internal const int MaxShares = 48;
	// R102m: the same-team 伤害代偿 scan is HEAVY (a global object find + a per-unit ability walk), so it is
	// throttled to one scan per this many seconds rather than run on every hit.
	internal const double ShareScanSeconds = 1.0;

	internal static int Reads;
	internal static int Errors;
	internal static int VictimsDropped;
	internal static int VariantsDropped;
	internal static int EntriesDropped;
	internal static int EntryReadErrors;
	// R102g: the FIRST `InvokingCondition.Check` failure, verbatim -- the R102f call threw on every entry
	// (entryReadErrors ~450) yet `CheckLimit` worked, so the failure is in the Check ARGUMENTS. One message
	// names it instead of guessing across another replay.
	internal static string ChkError = "";

	private sealed class Entry
	{
		internal int I;
		internal int Ty;
		internal int P0, P1, P2;
		internal bool Give;
		internal bool Deleted;
		internal int Timing;
		internal int Range;
		internal int TalentId;
		// R113 probe: the grant instance and its master row, as raw pointers (0 = unreadable). They are
		// what distinguishes "two copies of one rule" from "two rules with the same value".
		internal long TalentPtr;
		internal long TalentDataPtr;
		internal int Act;
		internal bool IsGiven;
		internal int GiveIndex;
		// R102b: the fields that could gate application but the fold never reads. `Cond` is the prime
		// suspect -- a granted 被伤害 entry with an unmet condition would be applied by the chain (which
		// ignores conditions) but skipped by the game.
		internal string Cond = "";
		// R102e: the SAME clauses as `Cond`, but with the fields `CondText` never reads -- the comparison
		// operator `AbilityTrigger.option` and `GetDistinctionNumber()` -- so ==/>=/</<=/Or/Mod can be told
		// apart. Format: `t{type}/n{num}/o{option}/d{dist}` per clause, clauses joined by `|`.
		internal string Conds = "";
		// R102f: the GAME'S OWN verdict for this granted entry -- `InvokingCondition.Check(victim, null)`.
		// Instead of decoding `option=42` / `GiveTalent` semantics ourselves, ask the game whether the
		// condition currently holds for this victim. `Lim` = `CheckLimit(TalentData)`.
		internal bool Chk;
		internal bool Lim;
		// R102j: WHO granted this entry, and that giver's OWN activate condition. `ownerAction` is a
		// `TalentAction` (the giver); `TalentAction.m_activateCondition` is the real gate (for the 城塞 the
		// 30%/60% tiers are `1060 伤害代偿` gated by `IsOverSkillActivated`, granted by ホルテウス).
		internal string Own = "";
		internal string OCraw = "";
		internal int TotalAct;
		internal bool ActiveBack;
		internal bool RangeSelf;
		internal bool MultiRange;
		internal bool SpecialRange;
		internal int P3;
		internal bool AddParamBuff;
		internal bool PlayAttack;
		internal int AutoSkillIndex;
	}

	private sealed class Variant
	{
		internal string Sig;
		internal List<Entry> Entries;
		internal int N;
		// R102e: the TRUE `m_giveTalentData.Count` at capture (before the per-read cap), so "the list grew
		// / shrank" is visible even when the capped entry rows are unchanged.
		internal int RawCount;
		internal double FirstT, LastT;
	}

	private sealed class Victim
	{
		internal string Name;
		internal int Team;
		internal int Captures;
		internal readonly List<Variant> Variants = new List<Variant>(2);
	}

	private static readonly List<Victim> _victims = new List<Victim>();
	// R102e: keyed by name+team, NOT name alone -- two 城塞 (team 1 and team 2) share a display name and
	// the name-only key merged their two `m_giveTalentData` lists into one bogus victim.
	private static readonly Dictionary<string, Victim> _byKey = new Dictionary<string, Victim>();

	/// <summary>Record the victim's granted-talent list once (and again only while the list SHAPE changes,
	/// up to a small bound). Never throws outwards; every failure is counted.</summary>
	internal static void Capture(BattleObject bo, string name, double t)
	{
		try
		{
			if (GameRef.IsNull(bo)) return;
			if (name == null || name == "?") return;
			int team = ReadTeam(bo);
			string key = name + "|" + team;
			Victim v;
			bool known = _byKey.TryGetValue(key, out v);
			if (known && v.Captures >= MaxCapturesPerVictim) return;
			var list = bo.m_giveTalentData;
			if (list == null) return;
			Reads++;
			int rawCount = list.Count;
			int n = rawCount;
			int capped = 0;
			if (n > MaxEntriesPerVictim) { capped = n - MaxEntriesPerVictim; n = MaxEntriesPerVictim; }
			if (capped > 0) EntriesDropped += capped;
			var entries = new List<Entry>(n);
			var sig = new StringBuilder(96);
			for (int i = 0; i < n; i++)
			{
				Entry e = ReadEntry(list, i, bo);
				if (e == null) continue;
				entries.Add(e);
				sig.Append(e.Ty).Append('/').Append(e.P0).Append('/').Append(e.P1).Append('/').Append(e.P2)
				   .Append('/').Append(e.P3)
				   .Append('/').Append(e.Give ? 1 : 0).Append('/').Append(e.Deleted ? 1 : 0)
				   .Append('/').Append(e.Timing).Append('/').Append(e.Range).Append('/').Append(e.TalentId)
				   .Append('/').Append(e.IsGiven ? 1 : 0).Append('/').Append(e.Act).Append('/').Append(e.TotalAct)
				   .Append('/').Append(e.ActiveBack ? 1 : 0)
				   .Append('/').Append(e.RangeSelf ? 1 : 0).Append('/').Append(e.MultiRange ? 1 : 0)
				   .Append('/').Append(e.SpecialRange ? 1 : 0)
				   .Append('/').Append(e.AddParamBuff ? 1 : 0).Append('/').Append(e.PlayAttack ? 1 : 0)
				   .Append('/').Append(e.AutoSkillIndex)
				   .Append('/').Append('[').Append(e.Cond).Append(']')
				   .Append('/').Append('{').Append(e.Conds).Append('}')
				   .Append('/').Append(e.Chk ? 1 : 0).Append('/').Append(e.Lim ? 1 : 0)
				   .Append('/').Append('[').Append(e.Own).Append(']')
				   .Append('/').Append('{').Append(e.OCraw).Append('}').Append(';');
			}
			// R102m: the OTHER half of the victim's 被伤害 -- the same-team 伤害代偿 carrier (throttled).
			try { ScanShares(bo, t); } catch { }

			string s = sig.ToString();
			if (!known)
			{
				if (_victims.Count >= MaxVictims) { VictimsDropped++; return; }
				v = new Victim();
				v.Name = name;
				v.Team = team;
				_victims.Add(v);
				_byKey[key] = v;
			}
			v.Captures++;
			for (int k = 0; k < v.Variants.Count; k++)
			{
				if (v.Variants[k].Sig == s) { v.Variants[k].N++; v.Variants[k].LastT = t; return; }
			}
			if (v.Variants.Count >= MaxVariantsPerVictim) { VariantsDropped++; return; }
			var nv = new Variant();
			nv.Sig = s;
			nv.Entries = entries;
			nv.N = 1;
			nv.RawCount = rawCount;
			nv.FirstT = t;
			nv.LastT = t;
			v.Variants.Add(nv);
		}
		catch { Errors++; }
	}

	private static int ReadTeam(BattleObject bo)
	{
		try { return (int)bo.TeamType; } catch { return -1; }
	}

	/// <summary>One raw entry. Every field is read in its own guard: the interop getters for some of these
	/// (e.g. `ownerAction`) are known to throw, so a single unreadable field must not lose the row.</summary>
	private static Entry ReadEntry(Il2CppSystem.Collections.Generic.List<BattleObject.GiveTalentData> list, int i, BattleObject bo)
	{
		try
		{
			var gd = list[i];
			if (gd == null) return null;
			var e = new Entry();
			e.I = i;
			try { e.Deleted = gd.isDeleted; } catch { EntryReadErrors++; }
			try { e.Give = gd.give; } catch { EntryReadErrors++; }
			var t = null as Talent;
			try { t = gd.talent; } catch { EntryReadErrors++; }
			if (t == null) { try { t = gd.original; } catch { EntryReadErrors++; } }
			if (t == null) return e;
			try { e.IsGiven = t.IsGiven(); } catch { EntryReadErrors++; }
			try { e.GiveIndex = t.GetGiveIndex(); } catch { EntryReadErrors++; }
			var td = null as TalentData;
			try { td = t.TalentData; } catch { EntryReadErrors++; }
			if (td != null)
			{
				try { e.Ty = (int)td.TalentType; } catch { EntryReadErrors++; }
				try { e.P0 = td.GetParam(0); } catch { EntryReadErrors++; }
				try { e.P1 = td.GetParam(1); } catch { EntryReadErrors++; }
				try { e.P2 = td.GetParam(2); } catch { EntryReadErrors++; }
				try { e.Timing = (int)td.GetTriggerTiming(); } catch { EntryReadErrors++; }
				try { e.Act = td._ActivateCount_k__BackingField; } catch { EntryReadErrors++; }
				try { e.TotalAct = td.TotalActivateCount; } catch { EntryReadErrors++; }
				try { e.ActiveBack = td.IsActiveForBackAttack; } catch { EntryReadErrors++; }
				try { e.RangeSelf = td.IsRangeSelf(); } catch { EntryReadErrors++; }
				try { e.MultiRange = td.IsMultiRange(); } catch { EntryReadErrors++; }
				try { e.SpecialRange = td.IsSpecialRange(); } catch { EntryReadErrors++; }
				try { e.P3 = td.GetParam(3); } catch { EntryReadErrors++; }
				try { e.AddParamBuff = td.IsAddParamBuff(); } catch { EntryReadErrors++; }
				try { e.PlayAttack = td.IsPlayAttack; } catch { EntryReadErrors++; }
				try { e.AutoSkillIndex = td.AutoSkillForPassiveSkillIndex; } catch { EntryReadErrors++; }
			}
			try
			{
				var at = t.m_abilityTalent;
				if (at != null)
				{
					e.Range = (int)at.range;
					e.TalentId = at.talentId;
				}
			}
			catch { EntryReadErrors++; }
			// R113 probe: the identities the duplicate-copy decision needs. One guard each so a throwing
			// getter costs a zero, never the row.
			try { e.TalentPtr = t.Pointer.ToInt64(); } catch { EntryReadErrors++; }
			try { if (td != null) e.TalentDataPtr = td.Pointer.ToInt64(); } catch { EntryReadErrors++; }
			// R102b: the structured trigger condition (same decoder the ability roster uses).
			try { e.Cond = AbilityRoster.CondText(t.m_triggerCondition); } catch { EntryReadErrors++; }
			// R102e: the SAME clauses WITH the comparison operator + distinction number, which CondText
			// drops -- without them ==/>=/</<=/Or/Mod are indistinguishable and the predicate unsolvable.
			try { e.Conds = CondsRaw(t.m_triggerCondition); } catch { EntryReadErrors++; }
			// R102f: the GAME'S OWN verdict -- instead of decoding `option=42`/`GiveTalent` ourselves, ask
			// the game whether this granted entry's condition currently holds for THIS victim. Each call is
			// in its own guard: a single throw must not lose the row (and must not disturb the fold path).
			try
			{
				var ic = t.m_triggerCondition;
				if (ic != null) e.Chk = ic.Check(bo, new Il2CppSystem.Nullable<int>());
			}
			catch (System.Exception ex) { EntryReadErrors++; NoteChkError(ex); }
			try
			{
				var ic = t.m_triggerCondition;
				if (ic != null && td != null) e.Lim = ic.CheckLimit(td);
			}
			catch { EntryReadErrors++; }
			// R102j: the GIVER of this entry (`GiveTalentData.ownerAction` -> `TalentAction`) and that
			// giver's OWN activate condition. Read separately: the name and the condition each in their own
			// guard, so one unreadable field cannot lose the row.
			try
			{
				var oa = gd.ownerAction;
				if (oa != null)
				{
					try { e.OCraw = CondsRaw(oa.m_activateCondition); } catch { EntryReadErrors++; }
					try { e.Own = oa.GetType().Name; } catch { EntryReadErrors++; }
				}
			}
			catch { EntryReadErrors++; }
			return e;
		}
		catch { EntryReadErrors++; return null; }
	}

	/// <summary>R102e: `InvokingCondition.m_data` decoded WITH the comparison operator and the resolved
	/// distinction number -- the two things <see cref="AbilityRoster.CondText"/> omits, so the exported
	/// condition string cannot tell "count == 1" from "count >= 1" from "Or"/"Mod"/"Inversion". One clause
	/// is `t{type}/n{num}/o{option}/d{dist}`; clauses are joined by `|`. `o` is `AbilityTrigger.option`
	/// (an `OptionTypeString` list), `d` is `GetDistinctionNumber()`. Every field is read in its own guard: a
	/// single unreadable field must not lose the row (the same reason `ReadEntry` guards each getter).</summary>
	private static string CondsRaw(InvokingCondition ic)
	{
		var sb = new StringBuilder(64);
		try
		{
			if (ic == null) return "";
			var list = ic.m_data;
			if (list == null) return "";
			int cap = list.Count < 6 ? list.Count : 6;
			for (int i = 0; i < cap; i++)
			{
				try
				{
					var at = list[i];
					if (at == null) continue;
					int ty = -1, dist = -1, num = -1;
					var opt = "";
					try { ty = (int)at.type; } catch { }
					// `option` is a List<string> of the comparison operators (the OptionTypeString_* constants,
					// e.g. ">=" / "=="), NOT a scalar enum -- join them so "==" vs ">=" is visible in the dump.
					try
					{
						var opts = at.option;
						if (opts != null)
						{
							for (int q = 0; q < opts.Count && q < 3; q++)
							{
								if (q > 0) opt += ",";
								opt += opts[q];
							}
						}
					}
					catch { }
					try { dist = at.GetDistinctionNumber(); } catch { }
					try { var nums = at.num; if (nums != null && nums.Count > 0) num = GameRef.Dec(nums[0]); } catch { }
					if (sb.Length > 0) sb.Append(';');
					sb.Append('t').Append(ty).Append("/n").Append(num)
					  .Append("/o").Append(opt).Append("/d").Append(dist);
				}
				catch { }
			}
		}
		catch { }
		return sb.ToString();
	}

	/// <summary>R102g: remember the first `Check` failure's message (bounded), so one replay names the cause
	/// instead of a silent counter. Never throws outward.</summary>
	private static void NoteChkError(System.Exception ex)
	{
		try
		{
			if (ChkError.Length != 0) return;
			string m = ex.GetType().Name + ": " + ex.Message;
			ChkError = m.Length > 220 ? m.Substring(0, 220) : m;
		}
		catch { }
	}

	// ---------------------------------------------------------------- R102m: the "分担" (damage-substitution) scan

	/// <summary>R102m: one same-team unit that carries a `1060 伤害代偿` talent, with that talent's param and
	/// whether its condition (`IsOverSkillActivated`) currently holds. The 城塞's -30%/-60% is NOT a 1006 entry
	/// on the victim -- it is a substitution by an ALLY (measured: the ally's `taken` is ~200x the 城塞's), and
	/// the ally's over-skill tier is what picks 30% vs 60%. The victim's own list cannot show it, so it is
	/// enumerated separately.</summary>
	private sealed class Share
	{
		internal string Name = "";
		internal int Team;
		internal int P;
		internal bool Active;
		internal int N;
		internal double FirstT, LastT;
	}

	/// <summary>R102n: the same-team 1060 state as a TIME LINE. The per-state ranges overlapped (both the 30%
	/// and the 60% tier were "seen" across crossing intervals), so they could not be aligned to a hit; a
	/// signature-deduped variant list can. `Sig` = `name|team|p|active` clauses joined by `;`, sorted.</summary>
	private sealed class ShareVar
	{
		internal string Sig = "";
		internal int N;
		internal double FirstT, LastT;
	}

	private static readonly List<Share> _shares = new List<Share>();
	private static readonly List<ShareVar> _shareVars = new List<ShareVar>();
	private static double _shareLastScan = double.NegativeInfinity;
	internal static int ShareScans;
	internal static int ShareErrors;

	/// <summary>Enumerate the battle's units (a global object find, so throttled) and, for every unit on the
	/// victim's OWN team, walk its abilities for a `1060 伤害代偿` talent. Never throws outwards.</summary>
	private static void ScanShares(BattleObject victim, double t)
	{
		if (t - _shareLastScan < ShareScanSeconds) return;
		_shareLastScan = t;
		ShareScans++;
		var parts = new List<string>(8);
		try
		{
			int team = ReadTeam(victim);
			Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppReferenceArray<UnityEngine.Object> found =
				UnityEngine.Resources.FindObjectsOfTypeAll(Il2CppInterop.Runtime.Il2CppType.Of<BattleObject>());
			if (found == null) return;
			for (int i = 0; i < found.Length; i++)
			{
				try
				{
					BattleObject u = found[i] == null ? null : found[i].TryCast<BattleObject>();
					if (u == null || GameRef.IsNull(u)) continue;
					if (ReadTeam(u) != team) continue;
					string nm = ""; try { nm = u.Name; } catch { }
					var abil = u.m_ability;
					if (abil == null) continue;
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
									RecordShare(nm, team, p0, act, t);
									parts.Add(nm + "|" + team + "|" + p0 + "|" + (act ? 1 : 0));
								}
								catch { ShareErrors++; }
							}
						}
						catch { ShareErrors++; }
					}
				}
				catch { ShareErrors++; }
			}
			RecordShareVar(parts, t);
		}
		catch { ShareErrors++; }
	}

	/// <summary>R102n: one same-team 1060 state snapshot as a signature-deduped variant (sorted, so the
	/// enumeration order cannot split one state into two).</summary>
	private static void RecordShareVar(List<string> parts, double t)
	{
		parts.Sort(System.StringComparer.Ordinal);
		string sig = string.Join(";", parts);
		for (int i = 0; i < _shareVars.Count; i++)
		{
			if (_shareVars[i].Sig == sig) { _shareVars[i].N++; _shareVars[i].LastT = t; return; }
		}
		if (_shareVars.Count >= MaxShares) return;
		var v = new ShareVar();
		v.Sig = sig; v.N = 1; v.FirstT = t; v.LastT = t;
		_shareVars.Add(v);
	}

	private static void RecordShare(string name, int team, int p, bool active, double t)
	{
		for (int i = 0; i < _shares.Count; i++)
		{
			Share s = _shares[i];
			if (s.Name == name && s.Team == team && s.P == p && s.Active == active)
			{ s.N++; s.LastT = t; return; }
		}
		if (_shares.Count >= MaxShares) return;
		var ns = new Share();
		ns.Name = name; ns.Team = team; ns.P = p; ns.Active = active;
		ns.N = 1; ns.FirstT = t; ns.LastT = t;
		_shares.Add(ns);
	}

	internal static void Reset()
	{
		_victims.Clear();
		_byKey.Clear();
		_shares.Clear();
		_shareVars.Clear();
		_shareLastScan = double.NegativeInfinity;
		ShareScans = 0; ShareErrors = 0;
		Reads = 0; Errors = 0; VictimsDropped = 0; VariantsDropped = 0;
		EntriesDropped = 0; EntryReadErrors = 0; ChkError = "";
	}

	internal static string Summary()
	{
		return "读取=" + Reads + " 单位=" + _victims.Count + " 变体丢弃=" + VariantsDropped
			+ " 单位丢弃=" + VictimsDropped + " 条目丢弃=" + EntriesDropped
			+ " 字段错误=" + EntryReadErrors + " 错误=" + Errors;
	}

	internal static void AppendJson(StringBuilder sb)
	{
		sb.Append(",\"giveTalentRaw\":{\"schemaVersion\":\"1.0\",\"method\":\"raw-give-list/1\"")
		  .Append(",\"reads\":").Append(Reads)
		  .Append(",\"errors\":").Append(Errors)
		  .Append(",\"entryReadErrors\":").Append(EntryReadErrors)
		  .Append(",\"chkError\":\"").Append(JsonText.Str(ChkError)).Append('"')
		  .Append(",\"shareScans\":").Append(ShareScans)
		  .Append(",\"shareErrors\":").Append(ShareErrors)
		  .Append(",\"shareTrackedScans\":").Append(GivenShareRegistry.TrackedScans)
		  .Append(",\"shareFallbackScans\":").Append(GivenShareRegistry.FallbackScans)
		  .Append(",\"victims\":").Append(_victims.Count)
		  .Append(",\"victimsDropped\":").Append(VictimsDropped)
		  .Append(",\"variantsDropped\":").Append(VariantsDropped)
		  .Append(",\"entriesDropped\":").Append(EntriesDropped)
		  .Append(",\"maxVictims\":").Append(MaxVictims)
		  .Append(",\"maxEntriesPerVictim\":").Append(MaxEntriesPerVictim)
		  .Append(",\"units\":[");
		for (int i = 0; i < _victims.Count; i++)
		{
			if (i > 0) sb.Append(',');
			Victim v = _victims[i];
			sb.Append("{\"name\":\"").Append(JsonText.Str(v.Name)).Append("\",\"team\":").Append(v.Team)
			  .Append(",\"captures\":").Append(v.Captures)
			  .Append(",\"variants\":[");
			for (int k = 0; k < v.Variants.Count; k++)
			{
				if (k > 0) sb.Append(',');
				Variant va = v.Variants[k];
				sb.Append("{\"n\":").Append(va.N)
				  .Append(",\"raw\":").Append(va.RawCount)
				  .Append(",\"firstT\":").Append(va.FirstT.ToString("F2", CultureInfo.InvariantCulture))
				  .Append(",\"lastT\":").Append(va.LastT.ToString("F2", CultureInfo.InvariantCulture))
				  .Append(",\"entries\":[");
				for (int j = 0; j < va.Entries.Count; j++)
				{
					if (j > 0) sb.Append(',');
					Entry e = va.Entries[j];
					sb.Append("{\"i\":").Append(e.I).Append(",\"ty\":").Append(e.Ty)
					  .Append(",\"p0\":").Append(e.P0).Append(",\"p1\":").Append(e.P1).Append(",\"p2\":").Append(e.P2)
					  .Append(",\"give\":").Append(e.Give ? "true" : "false")
					  .Append(",\"del\":").Append(e.Deleted ? "true" : "false")
					  .Append(",\"tt\":").Append(e.Timing).Append(",\"rng\":").Append(e.Range)
					  .Append(",\"tid\":").Append(e.TalentId).Append(",\"act\":").Append(e.Act)
					  .Append(",\"giv\":").Append(e.IsGiven ? "true" : "false")
					  .Append(",\"gidx\":").Append(e.GiveIndex)
					  .Append(",\"tid\":").Append(e.TalentId)
					  // R113 probe: the two object identities. `tptr` is the grant INSTANCE, `tdptr` the
					  // master row; "two entries are two copies of one rule" is only decidable with them
					  // (the `craw` text is the CONDITION, and the same condition text says nothing about
					  // which talent row the grant points at). Decimal, 0 = unreadable.
					  .Append(",\"tptr\":").Append(e.TalentPtr)
					  .Append(",\"tdptr\":").Append(e.TalentDataPtr)
					  .Append(",\"cond\":\"").Append(JsonText.Str(e.Cond)).Append('"')
					  .Append(",\"craw\":\"").Append(JsonText.Str(e.Conds)).Append('"')
					  .Append(",\"chk\":").Append(e.Chk ? "true" : "false")
					  .Append(",\"lim\":").Append(e.Lim ? "true" : "false")
					  .Append(",\"own\":\"").Append(JsonText.Str(e.Own)).Append('"')
					  .Append(",\"ocraw\":\"").Append(JsonText.Str(e.OCraw)).Append('"')
					  .Append(",\"tac\":").Append(e.TotalAct)
					  .Append(",\"abk\":").Append(e.ActiveBack ? "true" : "false")
					  .Append(",\"rself\":").Append(e.RangeSelf ? "true" : "false")
					  .Append(",\"mrange\":").Append(e.MultiRange ? "true" : "false")
					  .Append(",\"srange\":").Append(e.SpecialRange ? "true" : "false")
					  .Append(",\"p3\":").Append(e.P3)
					  .Append(",\"apb\":").Append(e.AddParamBuff ? "true" : "false")
					  .Append(",\"play\":").Append(e.PlayAttack ? "true" : "false")
					  .Append(",\"ask\":").Append(e.AutoSkillIndex)
					  .Append('}');
				}
				sb.Append("]}");
			}
			sb.Append("]}");
		}
		// R102m: the same-team 伤害代偿 carriers seen by the throttled scan (the OTHER half of the victim's
		// 被伤害 -- the -30%/-60% is substituted by an ally, so it never appears in the victim's own list).
		sb.Append("],\"shares\":[");
		for (int i = 0; i < _shares.Count; i++)
		{
			if (i > 0) sb.Append(',');
			Share sh = _shares[i];
			sb.Append("{\"name\":\"").Append(JsonText.Str(sh.Name)).Append("\",\"team\":").Append(sh.Team)
			  .Append(",\"p\":").Append(sh.P)
			  .Append(",\"active\":").Append(sh.Active ? "true" : "false")
			  .Append(",\"n\":").Append(sh.N)
			  .Append(",\"firstT\":").Append(sh.FirstT.ToString("F2", CultureInfo.InvariantCulture))
			  .Append(",\"lastT\":").Append(sh.LastT.ToString("F2", CultureInfo.InvariantCulture))
			  .Append('}');
		}
		// R102n: the same-team 1060 state as a time line (signature-deduped), so it can be aligned to a hit.
		sb.Append("],\"shareTimeline\":[");
		for (int i = 0; i < _shareVars.Count; i++)
		{
			if (i > 0) sb.Append(',');
			ShareVar sv = _shareVars[i];
			sb.Append("{\"n\":").Append(sv.N)
			  .Append(",\"firstT\":").Append(sv.FirstT.ToString("F2", CultureInfo.InvariantCulture))
			  .Append(",\"lastT\":").Append(sv.LastT.ToString("F2", CultureInfo.InvariantCulture))
			  .Append(",\"sig\":\"").Append(JsonText.Str(sv.Sig)).Append('"')
			  .Append('}');
		}
		sb.Append("]}");
	}
}
