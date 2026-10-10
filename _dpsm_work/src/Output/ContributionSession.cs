using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace DpsMeter;

/// <summary>
/// The contribution view the overlay shows: the result plus why it may not be available.
/// A missing result must be shown as "不可用" and never as zeros -- a measured 0 and "not computed"
/// are different statements.
/// </summary>
public sealed class ContributionView
{
	public ContributionResult Result;
	/// <summary>True when this is the CURRENT battle (false = the last finished one).</summary>
	public bool Live;
	public bool Usable = true;
	public string Unavailable;
	/// <summary>1.7.5: WHICH battle this view describes. The overlay header used the live session, so
	/// while showing the previous battle it printed "任务 0  0秒" next to a real table.</summary>
	public int QuestId;
	public double Seconds;
}

/// <summary>
/// 1.6.0 (阶段 E): project a battle into the contribution core's inputs. 1.7.0 adds the overlay view
/// (one compute path shared by the export and the dashboard, cached and throttled).
///
/// This is the ONLY place that knows both the battle model and the contribution core, which keeps
/// <see cref="Contribution"/> free of model/Plugin/IL2CPP dependencies so recon_probe can assert it.
///
/// The predicates here MUST mirror what the export itself does, or the dashboard would describe data
/// the file does not contain:
///   * only Type == "dmg"                                     (ExportService emits dmg events the same way)
///   * attacker identity only via AttackerKey                 (a name join would mix mirror units)
///   * folds only when e.Calc.Valid AND the same switch that gated calc.fold
///   * ability holders from the SAME two sources the export writes (AppendRoster + AppendTalentTable)
/// </summary>
public static class ContributionSession
{
	public static void BuildInputs(BattleSession s, bool useFolds,
		out List<ContributionHit> hits, out List<ContributionActor> roster)
	{
		hits = new List<ContributionHit>(s.Events == null ? 0 : s.Events.Count);
		if (s.Events != null)
		{
			for (int i = 0; i < s.Events.Count; i++)
			{
				BattleEvent e = s.Events[i];
				if (e == null || e.Type != "dmg") continue;
				var h = new ContributionHit
				{
					Damage = e.Amount,
					AttackerKey = e.AttackerKey,
					// CalcBreakdown is a struct: a hit that never got a chain has Valid == false.
					HasCalc = e.Calc.Valid,
					// R52: the victim rides along for the unresolved census only.
					Victim = e.Victim ?? "",
					VictimKey = e.VictimKey,
					// 1.7.12: the same-team flag rides along so the credit row can publish the friendly/hostile split.
					Friendly = e.Friendly,
				};
				if (h.HasCalc && useFolds && e.Calc.Fold != null)
				{
					if (e.Calc.FoldDropped > 0) h.FoldDropped = e.Calc.FoldDropped;
					for (int j = 0; j < e.Calc.Fold.Count; j++)
					{
						FoldStep f = e.Calc.Fold[j];
						if (f == null) continue;
						h.Folds.Add(new ContributionFold
						{
							Kind = f.Kind ?? "",
							Side = f.Side ?? "",
							Origin = f.Origin ?? "",
							Label = f.Label ?? "",
							ByUnit = f.ByUnit,
							Factor = f.Factor,
						});
					}
				}
				// 1.7.4 (阶段 G): the attack-power additions granted by TEAMMATES, already reduced to a fold
				// factor by the composition pass and written into the file as calc.atkAdd. Read from there, not
				// recomputed, so the section and the file cannot disagree about which giver gets what.
				if (h.HasCalc && useFolds && e.Calc.AtkAdd != null)
				{
					for (int j = 0; j < e.Calc.AtkAdd.Count; j++)
					{
						AtkAddRow ar = e.Calc.AtkAdd[j];
						if (ar == null) continue;
						h.Folds.Add(new ContributionFold
						{
							Kind = ar.Kind,
							Side = ar.Side,
							Origin = ar.Origin ?? "",
							Label = ar.Label ?? "",
							ByUnit = ar.ByUnit,
							Factor = ar.Factor,
							// R89 (方案B): carried so the roster pass below can replace a grant's holder
							// name with the unit that actually declares the addend.
							Granted = ar.Granted,
							HolderKey = ar.HolderKey,
							HolderName = ar.HolderName ?? "",
							DeclKeys = ar.DeclKeys ?? "",
						});
					}
				}
				hits.Add(h);
			}
		}

		roster = new List<ContributionActor>(s.OrderedActors == null ? 0 : s.OrderedActors.Count);
		if (s.OrderedActors != null)
		{
			for (int i = 0; i < s.OrderedActors.Count; i++)
			{
				ActorStats a = s.OrderedActors[i];
				if (a == null) continue;
				var ca = new ContributionActor
				{
					Key = a.Key,
					Name = a.Name ?? "",
					Team = (int)a.Team,
					Kind = a.Kind ?? "",
					Summon = a.IsSummonMerge,
				};
				if (a.Roster != null)
					for (int j = 0; j < a.Roster.Count; j++)
					{
						RosterAbility r = a.Roster[j];
						if (r == null) continue;
						if (r.Id != 0) ca.AbilityIds.Add(r.Id);
						if (!string.IsNullOrEmpty(r.Name)) ca.AbilityNames.Add(r.Name);
						// R52: the GRANT channel of this ability's talents, as "<type>/<param>". This is
						// the loadout-side evidence for "who could have handed the victim that modifier",
						// read from the same roster the export writes -- no new game read, no new hook.
						for (int k = 0; k < r.Talents.Count; k++)
						{
							TalentRef tr = r.Talents[k];
							if (tr == null) continue;
							string cond = tr.Cond ?? "";
							if (cond.IndexOf("GiveTalent", System.StringComparison.Ordinal) < 0) continue;
							string g = tr.Type.ToString(System.Globalization.CultureInfo.InvariantCulture)
								+ "/" + tr.P0.ToString(System.Globalization.CultureInfo.InvariantCulture);
							if (!ca.Grants.Contains(g)) ca.Grants.Add(g);
						}
						// R89 (方案B): the DECLARED addends, in the vocabulary the runtime read uses. This
						// is the loadout-side evidence that resolves a team-wide grant's giver (see
						// ContributionFold.Granted): the game writes Owner = the HOLDER for such a grant,
						// so the loadout is the only channel that names the declarer.
						for (int k = 0; k < r.Talents.Count; k++)
						{
							TalentRef tr = r.Talents[k];
							if (tr == null) continue;
							string dk = AtkAddDeclarePolicy.DeclKey(tr.Type, tr.P0, tr.P1, tr.P2);
							if (dk.Length > 0 && !ca.AtkAddDecls.Contains(dk)) ca.AtkAddDecls.Add(dk);
						}
					}
				if (a.TalentTable != null)
					for (int j = 0; j < a.TalentTable.Count; j++)
					{
						TalentUsage t = a.TalentTable[j];
						if (t == null) continue;
						if (t.AbilityId != 0) ca.AbilityIds.Add(t.AbilityId);
						if (!string.IsNullOrEmpty(t.Ability)) ca.AbilityNames.Add(t.Ability);
					}
				roster.Add(ca);
			}
		}
	}

	/// <summary>R89 (方案B): rewrite every GRANTED atkadd fold's giver from the HOLDER to the unit whose
	/// loadout DECLARES the addend.
	///
	/// WHY ON THE SESSION, NOT ON A COPY. The serialised `calc.atkAdd` and the `contribution` section are
	/// two views of ONE fact; resolving only the section would make the file and the section name different
	/// givers for the same fold. So the rewrite happens on the event data itself, before either is written.
	///
	/// WHY AT EXPORT TIME. Only the complete roster can answer this. A per-hit verdict has to answer before
	/// the roster exists, and a unit that joins later looks like "nobody declares it" on every earlier hit
	/// -- the trap the R87 census documents. The match is scoped to the HOLDER'S TEAM, which is what makes
	/// it decidable in a mirror battle where both sides field the same unit.
	///
	/// IDEMPOTENT: a fold that does not resolve falls back to its holder name, so calling this again with a
	/// fuller roster can only move a fold forward, never leave a stale declarer behind.</summary>
	public static void ResolveGrantedAtkAdd(BattleSession s)
	{
		if (s == null || s.Events == null || s.Events.Count == 0) return;
		bool any = false;
		for (int i = 0; i < s.Events.Count && !any; i++)
		{
			BattleEvent e = s.Events[i];
			if (e == null || e.Calc.AtkAdd == null) continue;
			for (int j = 0; j < e.Calc.AtkAdd.Count; j++)
				if (e.Calc.AtkAdd[j] != null && e.Calc.AtkAdd[j].Granted) { any = true; break; }
		}
		if (!any) { AtkAddFold.GrantFellBackToHolder = 0; return; }

		var teamOf = new Dictionary<int, int>();
		var declOf = new Dictionary<string, List<AtkAddDeclarer>>();
		if (s.OrderedActors != null)
		{
			for (int i = 0; i < s.OrderedActors.Count; i++)
			{
				ActorStats a = s.OrderedActors[i];
				if (a == null) continue;
				teamOf[a.Key] = (int)a.Team;
				if (a.Roster == null) continue;
				for (int j = 0; j < a.Roster.Count; j++)
				{
					RosterAbility r = a.Roster[j];
					if (r == null || r.Talents == null) continue;
					for (int k = 0; k < r.Talents.Count; k++)
					{
						TalentRef t = r.Talents[k];
						if (t == null) continue;
						string dk = AtkAddDeclarePolicy.DeclKey(t.Type, t.P0, t.P1, t.P2);
						if (dk.Length == 0) continue;
						List<AtkAddDeclarer> l;
						if (!declOf.TryGetValue(dk, out l)) { l = new List<AtkAddDeclarer>(2); declOf[dk] = l; }
						bool dup = false;
						for (int q = 0; q < l.Count; q++) if (l[q].Key == a.Key) { dup = true; break; }
						if (!dup)
							l.Add(new AtkAddDeclarer { Key = a.Key, Name = a.Name ?? "", Team = (int)a.Team });
					}
				}
			}
		}

		// R92 (方案 §RC-2): a GRANTED row whose matcher finds NO declarer falls back to its holder -- the
		// correct verdict for the holder's OWN addend that its loadout does not declare, and the only
		// reachable outcome for an unmodelled reference. Counted, because "how many grants are guesses" is
		// otherwise invisible. ASSIGNED, not accumulated: this method is idempotent and may run twice per
		// session (the live view and the export both settle the same rows).
		int fellBack = 0;
		for (int i = 0; i < s.Events.Count; i++)
		{
			BattleEvent e = s.Events[i];
			if (e == null || e.Calc.AtkAdd == null) continue;
			for (int j = 0; j < e.Calc.AtkAdd.Count; j++)
			{
				AtkAddRow ar = e.Calc.AtkAdd[j];
				if (ar == null || !ar.Granted) continue;
				string who = AtkAddGrantPolicy.Match(ar.DeclKeys, ar.HolderKey, teamOf, declOf);
				if (who == null) fellBack++;
				ar.ByUnit = (who != null) ? who : ar.HolderName;
			}
		}
		AtkAddFold.GrantFellBackToHolder = fellBack;
	}

	/// <summary>One-shot compute (no cache). The export path uses this.</summary>
	public static ContributionResult Compute(BattleSession s, bool useFolds)
	{
		// R89 (方案B): settle who granted what BEFORE either the events or the section are read, so the two
		// can never name different givers for the same fold. Idempotent, and a no-op once nothing is left
		// unresolved.
		ResolveGrantedAtkAdd(s);
		List<ContributionHit> hits;
		List<ContributionActor> roster;
		BuildInputs(s, useFolds, out hits, out roster);
		// P0-B (1.7.8): the ledger's reconciliationGap is measured against the SAME number
		// ExportService writes into totals.dealt (the sum over OrderedActors), so a reader can
		// subtract the two without wondering whether they are different definitions.
		double totalsDealt = 0.0;
		if (s.OrderedActors != null)
			for (int i = 0; i < s.OrderedActors.Count; i++)
				if (s.OrderedActors[i] != null) totalsDealt += s.OrderedActors[i].DamageDealt;
		return Contribution.Compute(hits, roster, 1, totalsDealt);
	}

	public static ContributionStats AppendJson(StringBuilder sb, BattleSession s, bool useFolds, bool training)
	{
		ContributionResult res = Compute(s, useFolds);
		Contribution.AppendJson(sb, res, BuildInfo.Version, s.QuestId);
		if (training) sb.Append("");   // shape kept identical; the training flag is reported by the caller
		return res.Stats;
	}

	// ---------------------------------------------------------------------------------------------
	// Overlay view. The dashboard must NOT recompute the whole battle every frame (the plan's F
	// requirement): the result is cached and refreshed at most once a second, and only when the event
	// count actually moved. The whole computation is O(hits x folds) (~30k operations here), so this
	// is about keeping the frame budget honest rather than about the cost being large today.
	// ---------------------------------------------------------------------------------------------

	// RF5: RefreshSeconds moved to Policy/ContributionCachePolicy.cs, together with the staleness rule and
	// the four reason strings. The STATE (below) stays here: it is display-level cache state.
	private static ContributionResult _cache;
	private static object _cacheSession;
	private static int _cacheEvents = -1;
	private static double _cacheAt = -1e9;
	private static bool _cacheUsedFolds;
	private static int _cacheQuest;
	private static double _cacheSeconds;
	// Round 41 (user decision): the generation the cached result was computed from. F9 must make the panel
	// stop showing pre-reset numbers even when the event count happens to be the same, so the cache cannot key
	// on the count alone.
	private static int _cacheGen;

	/// <summary>Bumped by every <see cref="Invalidate"/>: "the same session object, a new generation of data".</summary>
	public static int Generation { get; private set; }

	public static void Invalidate()
	{
		Generation++;
		_cache = null;
		_cacheSession = null;
		_cacheEvents = -1;
		_cacheAt = -1e9;
	}

	public static ContributionView Get(bool useFolds)
	{
		BattleSession s = Aggregator.Session;
		bool live = s != null && s.InBattle;
		if (live)
		{
			if (!useFolds) return Unavailable(true, CacheUnavailable.LiveNoFolds);
			if (s.Events == null || s.Events.Count == 0) return Unavailable(true, CacheUnavailable.LiveNoEvents);

			double now = Time.unscaledTime;
			// RF5: the four-way staleness rule is the policy's; session identity is still compared here.
			bool stale = ContributionCachePolicy.IsStale(ReferenceEquals(_cacheSession, s), _cacheEvents,
			                                             s.Events.Count, _cacheUsedFolds, useFolds, _cacheAt, now,
			                                             ContributionCachePolicy.RefreshSeconds, _cacheGen, Generation);
			if (stale)
			{
				_cache = Compute(s, useFolds);
				_cacheSession = s;
				_cacheEvents = s.Events.Count;
				_cacheAt = now;
				_cacheUsedFolds = useFolds;
				_cacheQuest = s.QuestId;
				_cacheSeconds = s.ActiveSeconds;
				_cacheGen = Generation;
			}
			return new ContributionView { Result = _cache, Live = true, Usable = _cache != null, QuestId = s.QuestId, Seconds = s.ActiveSeconds };
		}

		// Not in a battle: show the last computed result, clearly labelled as the previous battle.
		if (ContributionCachePolicy.SelectSource(false, _cache != null) == ViewSource.History)
			return new ContributionView { Result = _cache, Live = false, Usable = true, QuestId = _cacheQuest, Seconds = _cacheSeconds };
		return Unavailable(false, useFolds ? CacheUnavailable.HistoryNone : CacheUnavailable.HistoryNoneNoFolds);
	}

	/// <summary>An unusable view, with the reason text from the policy (one definition per string).</summary>
	private static ContributionView Unavailable(bool live, CacheUnavailable reason)
	{
		return new ContributionView { Live = live, Usable = false, Unavailable = ContributionCachePolicy.ReasonText(reason) };
	}
}
