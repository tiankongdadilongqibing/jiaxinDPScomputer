using System.Collections.Generic;
using System.Globalization;

namespace DpsMeter;

/// <summary>
/// R85: which END of a damage event the F6 detail page reads.
///
/// The page had one perspective since it existed -- "what did this unit DEAL" -- and every decision it
/// made named that end directly (the attacker builds the unit list, the victim is the F7 filter, the row
/// reads "→ victim 伤害 N"). 承伤明细 asks the mirror question about the SAME events, so the two ends are
/// simply swapped; keeping that swap in one pure place is what stops the two pages from drifting into two
/// subtly different behaviours (a filter the list offers but the matcher never accepts is exactly the
/// class of bug this repo has shipped before).
///
/// Pure on purpose: no Unity, no IL2CPP, no Plugin, no UI state. The behaviour suite compiles this file
/// and executes it, so the key/matcher agreement below is a checked invariant rather than a comment.
/// </summary>
internal static class DetailPerspective
{
	/// <summary>What an unresolvable attacker is called in 承伤明细. It is a real BUCKET, not a gap: a hit
	/// whose attacker could not be read still happened to the unit, so it must be countable and named
	/// rather than dropped. The name doubles as the filter key's name half, which is why it is a constant
	/// and not a literal typed twice.</summary>
	public const string UnknownSource = "未知来源";

	/// <summary>Which unit the page is showing -- the attacker in 输出明细, the victim in 承伤明细.
	/// Matches BOTH name and team: this content fields the same character NAME on both sides, and keying by
	/// name alone used to merge our unit with the enemy copy (that is how the enemy healer's 回復反転
	/// damage ended up on our healer's row). A team of 0 on the event is "unknown", not "enemy", so it is
	/// accepted rather than filtered out.</summary>
	public static bool SubjectMatches(BattleEvent e, string whoName, int whoTeam, bool taken)
	{
		if (e == null || e.Type != "dmg") return false;
		if (taken)
		{
			if (e.Victim != whoName) return false;
			if (e.VictimTeam != 0 && e.VictimTeam != whoTeam) return false;
			return true;
		}
		if (e.Attacker != whoName) return false;
		if (e.AttackerTeam != 0 && e.AttackerTeam != whoTeam) return false;
		return true;
	}

	/// <summary>
	/// R86/R97: may this unit be listed on the page at all?
	///
	/// 输出明细 lists EVERY party unit the session registered, and must keep doing so: a unit that dealt
	/// nothing is still a real answer ("this character contributed 0"), and hiding it would make the page
	/// silently disagree with the roster.
	///
	/// 承伤明细 is the mirror question, but it is NOT the mirror answer. A unit the battle never touched
	/// has no 承伤 record -- there is nothing to answer with -- yet step 1 of the page registers it anyway,
	/// so it used to enter the F11/F12 rotation (and the pinned bar's "n/N") as a row whose body could
	/// only ever print "(该角色本场没有受击事件)". The user reported exactly that. Drop it.
	///
	/// R97 EXCEPTION -- the shield. A unit whose バリア ate every attack has NO 受击 event either, because
	/// the shield stops the hit before `BattleObject.Damage` runs on the character (measured 2026-10-11:
	/// three units recorded 0/1/2 hits while their shields drained 14967 -> 0, and `[ABSPROBE] sum ...
	/// active=0` says no hit ever landed on an active shield). That unit is precisely the one being
	/// protected the most, so `shieldAbsorbCount > 0` keeps it on the list -- and the 护盾吸收 block R95
	/// added is what its body then prints. Without this term the feature would show NOTHING for exactly
	/// the units it exists for, which is the defect the user reported next.
	///
	/// Both tallies are the page's own, under the CURRENT perspective, so the list and the table are
	/// decided by the same numbers and cannot disagree about who is in the list. Kept pure and here
	/// (rather than inline in the renderer) because `Ui/OverlayUGUI.Rows.cs` cannot be compiled into the
	/// behaviour suite.
	/// </summary>
	public static bool Listable(bool taken, int eventCount, int shieldAbsorbCount)
	{
		return !taken || eventCount > 0 || shieldAbsorbCount > 0;
	}

	/// <summary>The display name of the source of a hit: the attacker, or <see cref="UnknownSource"/> when
	/// the game gave us none (the "?" the export carries).</summary>
	public static string SourceName(BattleEvent e)
	{
		if (e == null) return UnknownSource;
		return (string.IsNullOrEmpty(e.Attacker) || e.Attacker == "?") ? UnknownSource : e.Attacker;
	}

	/// <summary>The filter key of an event's counterparty -- "name#team". 输出明细 filters by the TARGET,
	/// 承伤明细 by the SOURCE. The key is built from the RAW team, exactly as the selectable list builds it,
	/// so a filter the list offers can never fail to match.</summary>
	public static string CounterpartyKey(BattleEvent e, bool taken)
	{
		if (e == null) return "";
		return taken ? (SourceName(e) + "#" + e.AttackerTeam) : (e.Victim + "#" + e.VictimTeam);
	}

	/// <summary>Does this event pass the F7 counterparty filter? An empty filter means "every one".</summary>
	public static bool CounterpartyMatches(BattleEvent e, string filter, bool taken)
	{
		if (string.IsNullOrEmpty(filter)) return true;
		return CounterpartyKey(e, taken) == filter;
	}

	// ---- the words ---------------------------------------------------------------------------------
	// They live here because a reader checks them: the page title, the amount column and the F7 label are
	// the three strings that tell which side of the fight is on screen.

	public static string PageTitle(bool taken) { return taken ? "承伤明细" : "伤害明细"; }
	public static string AmountWord(bool taken) { return taken ? "承伤" : "伤害"; }
	public static string FilterWord(bool taken) { return taken ? "来源" : "目标"; }

	// ---- R94: the shield column ---------------------------------------------------------------------
	// The remaining バリア value is SAMPLED on a timer (Runtime/ShieldTraceRegistry), not derived from the
	// events this page walks -- MEASURED 2026-10-10 (quest 411001): a shield that nullifies an attack stops
	// it before `BattleObject.Damage` is called on the character, so our side recorded 3 hits while the
	// shields drained past 22,597 and `[ABSPROBE] sum ... active=0` says the probe never saw a hit land on
	// an active shield. The words below are the only place the two readings become text.

	/// <summary>The per-hit suffix: the shield's remaining value AT THAT INSTANT, or "" when the unit had no
	/// shield up then. A value of 0 IS printed -- "the shield is up but spent" is a reading, and dropping it
	/// would make a drained-but-active shield look identical to no shield at all.</summary>
	public static string ShieldSuffix(int? life)
	{
		if (!life.HasValue) return "";
		return "   护盾 余 " + life.Value.ToString("N0", CultureInfo.InvariantCulture);
	}

	/// <summary>The pinned-bar digest for the selected unit, or "" when it never carried a shield in this
	/// battle. `lastActive` decides whether the final reading is a value or an explicit 0 (an expired shield
	/// reads back as 0, and printing that as a leftover amount would be a lie). R95 appends the absorbed
	/// total when there is one, because that is the number a reader wants and no event carries it.</summary>
	public static string ShieldSummary(bool everActive, int peak, bool lastActive, int lastLife, int absorbed)
	{
		if (!everActive) return "";
		return " · 护盾 峰值 " + peak.ToString("N0", CultureInfo.InvariantCulture)
			+ " · 末 " + (lastActive ? lastLife.ToString("N0", CultureInfo.InvariantCulture) : "0")
			+ (absorbed > 0 ? " · 吸收 " + absorbed.ToString("N0", CultureInfo.InvariantCulture) : "");
	}

	// ---- R95: the 护盾吸收 block ---------------------------------------------------------------------
	// A fully-absorbed attack leaves NO event: the shield stops it before `BattleObject.Damage` is called on
	// the character, so the 承伤明细 list is EMPTY for exactly the units that were being protected. These
	// rows fill that hole, and every word below says WHERE the number comes from -- it is a sampled delta,
	// not a game-reported hit, the attacker is unreadable, and it does not enter any total. A record that
	// looks like a measurement but is not is the one thing this repository's probes exist to prevent.

	/// <summary>How many rows the shield block prints before it caps. The list is short by construction (at
	/// most one row per sampled CHANGE, and only changes are stored), so this only ever bites on a
	/// pathologically long shield. R100: it bounds the merged timeline (<see cref="ShieldRows"/>), i.e. grants
	/// and drops together.</summary>
	public const int AbsorbMaxRows = 60;

	/// <summary>R100: does the block exist for this unit at all? A shield that was granted but NEVER hit used
	/// to print no block whatsoever -- the same "feature looks broken" reading R95a fixed for late hits, from
	/// the other side. A grant is a record too.</summary>
	public static bool ShieldBlockVisible(int grantCount, int absorbCount)
	{
		return grantCount + absorbCount > 0;
	}

	/// <summary>
	/// The block header. The provenance is part of the title on purpose, and so are the COUNTS and the TOTAL.
	///
	/// R95's first cut paged this block with the per-hit list above it, which was wrong: a unit whose shield
	/// was hit 12 times printed "本页 3/共 12 条" on page 1, and a unit whose hits all fell on a later page
	/// printed NOTHING AT ALL -- measured 2026-10-11 (quest 411001): メアリー's 5 absorbs all sit at
	/// t=77.5..94.4 s, so the first page showed no block, which reads as "the feature is broken" rather than
	/// "scroll right". The absorbs are not events of the paged list and are not filtered by F7, so they are
	/// shown whole.
	///
	/// R100: the block is the unit's shield TIMELINE (grants + drops), so the title names both counts. The
	/// grants are what make the timeline readable: MEASURED 2026-10-11 (quest 411001, 1.7.51) the same unit's
	/// shield stood from t=2.9 s and was first hit at t=78.6 s, and a header that only counted drops implied
	/// the shield had only existed for the last 21 s.
	/// </summary>
	public static string ShieldBlockTitle(int grants, int absorbs, int absorbedTotal)
	{
		return "—— 护盾时间线(采样推得;授予 " + grants.ToString(CultureInfo.InvariantCulture)
			+ " 次 · 吸收 " + absorbs.ToString(CultureInfo.InvariantCulture)
			+ " 条 · 合计 " + absorbedTotal.ToString("N0", CultureInfo.InvariantCulture) + ";来源不可读) ——";
	}

	/// <summary>The tail row when the block was capped, so a truncated list can never look complete.</summary>
	public static string AbsorbTailRow(int shown, int total)
	{
		return "… 仅显示前 " + shown.ToString(CultureInfo.InvariantCulture)
			+ " 条,共 " + total.ToString(CultureInfo.InvariantCulture) + " 条";
	}

	/// <summary>
	/// How many absorb rows to print for a unit that observed `total` drops: ALL of them, capped.
	///
	/// This one line is the R95a fix, and it lives here for a reason a comment cannot serve: the regression
	/// it undoes was a renderer-side paging rule, and the renderer (`Ui/OverlayUGUI.Rows.cs`) is not compiled
	/// into the behaviour suite, so an inline loop could never be held to anything. As a pure verdict it can.
	/// </summary>
	public static int AbsorbRowsToShow(int total)
	{
		return total < AbsorbMaxRows ? total : AbsorbMaxRows;
	}

	/// <summary>One absorbed hit. `remaining` is the shield's value AFTER the drop (null when the drop also
	/// turned the shield off, where the value means nothing).
	///
	/// R105: the TIME leads the row. The block is a timeline, so the change instant is the column a reader
	/// scans; putting it before the ordinal makes every row start with the same shape ("t=…") instead of
	/// starting with a varying-width "1. "/"10. " that pushed the times out of line.</summary>
	public static string AbsorbLine(int idx, string time, int amount, bool ended, int? remaining)
	{
		string tail = ended
			? "   护盾结束(可能为吸收,也可能为到期)"
			: (remaining.HasValue ? "   余 " + remaining.Value.ToString("N0", CultureInfo.InvariantCulture) : "");
		return time + "  " + idx + ". 护盾 -" + amount.ToString("N0", CultureInfo.InvariantCulture)
			+ tail + "   (来源不可读)";
	}

	/// <summary>R100: one row of the shield block -- a GRANT (a rise) or an ABSORB (a measured drop).</summary>
	public struct ShieldRow
	{
		public bool IsGrant;

		/// <summary>Battle-clock time of the sample that showed the change.</summary>
		public double T;

		/// <summary>Grant only: the value AFTER the rise.</summary>
		public int Life;

		/// <summary>Drop only: the measured fall.</summary>
		public int Amount;

		/// <summary>Drop only: it turned the shield off in the same step, so it may be an expiry rather than
		/// an absorption (see <see cref="AbsorbKind.Ended"/>).</summary>
		public bool Ended;

		/// <summary>Grant only: seconds until the NEXT recorded change, or 0 on the last row and whenever the
		/// battle had a failed reading (see <see cref="ShieldRows"/>).</summary>
		public double IdleSeconds;
	}

	/// <summary>
	/// R100: merge the two sampled lists into the block's row order. Both are appended in time order, so this
	/// is a merge rather than a sort. A grant and a drop at the same instant put the grant first: the value has
	/// to appear before the hit that spends it.
	///
	/// `readingsIntact` is the honesty gate on the idle annotation. Samples are stored only when a reading
	/// CHANGES, so "nothing was recorded for 43 s" does mean "the value stood still for 43 s" -- unless a
	/// reading FAILED in between, in which case the change could have happened earlier and gone unseen (R99
	/// counts those failures in `ShieldTrace.Unreadable`, and an unreadable reading is not a sample). The
	/// caller passes `Unreadable == 0`; the verdict lives here so the behaviour suite can hold it.
	/// </summary>
	public static List<ShieldRow> ShieldRows(IReadOnlyList<ShieldGrant> grants, IReadOnlyList<ShieldAbsorb> absorbs, bool readingsIntact)
	{
		int gn = grants == null ? 0 : grants.Count;
		int an = absorbs == null ? 0 : absorbs.Count;
		List<ShieldRow> rows = new List<ShieldRow>(gn + an);
		int gi = 0, ai = 0;
		while (gi < gn || ai < an)
		{
			ShieldRow row;
			row.IdleSeconds = 0.0;
			if (ai >= an || (gi < gn && grants[gi].T <= absorbs[ai].T))
			{
				ShieldGrant g = grants[gi++];
				row.IsGrant = true;
				row.T = g.T;
				row.Life = g.Life;
				row.Amount = 0;
				row.Ended = false;
			}
			else
			{
				ShieldAbsorb a = absorbs[ai++];
				row.IsGrant = false;
				row.T = a.T;
				row.Life = 0;
				row.Amount = a.Amount;
				row.Ended = a.Kind == AbsorbKind.Ended;
			}
			rows.Add(row);
		}
		if (readingsIntact)
			for (int i = 0; i + 1 < rows.Count; i++)
			{
				if (!rows[i].IsGrant) continue;
				ShieldRow row = rows[i];
				row.IdleSeconds = rows[i + 1].T - row.T;
				rows[i] = row;
			}
		return rows;
	}

	/// <summary>R100: one grant row. `idleSeconds` &gt; 0 appends the untouched stretch that follows it, which
	/// is the reason these rows exist at all -- "授予 19,065" and then "吸收 7,000" 43 s later says the shield
	/// stood there untouched, where the drop list alone said nothing happened until the shield appeared out of
	/// nowhere. Callers pass 0 when the battle had a failed reading (see <see cref="ShieldRows"/>).
	///
	/// R105: the TIME leads the row, for the same reason as <see cref="AbsorbLine"/> -- grants and drops share
	/// one block, so their left edges have to line up or the merged timeline stops being scannable.</summary>
	public static string ShieldGrantLine(int idx, string time, int life, double idleSeconds)
	{
		string idle = idleSeconds > 0.0
			? "   此后 " + idleSeconds.ToString("0.#", CultureInfo.InvariantCulture) + "s 无变化"
			: "";
		return time + "  " + idx + ". 护盾 授予 " + life.ToString("N0", CultureInfo.InvariantCulture)
			+ idle + "   (来源不可读)";
	}

	/// <summary>What 承伤明细 prints when no hit LANDED on the unit. R95: a unit whose shield ate everything
	/// is not "a unit nothing happened to", so the wording has to say which of the two it is. R100: a unit
	/// whose shield was only ever GRANTED is a third case -- saying "护盾吸收了 0 次" there would be wrong as
	/// well as useless, so the grant count gets its own sentence.</summary>
	public static string NoTakenLine(bool hasAbsorbs, int absorbCount, int grantCount)
	{
		if (hasAbsorbs)
			return "(该角色本场没有落地的受击事件;护盾吸收了 " + absorbCount.ToString(CultureInfo.InvariantCulture) + " 次,见下)";
		if (grantCount > 0)
			return "(该角色本场没有落地的受击事件;护盾被授予 " + grantCount.ToString(CultureInfo.InvariantCulture) + " 次,一次都没被打到,见下)";
		return "(该角色本场没有受击事件)";
	}

	// ---- R103: the merged 承伤明细 timeline (受击 + 回复 + 上限变化) ------------------------------------
	// 承伤明细 used to list only the DAMAGE the unit took. The user asked to see the two other things that
	// happen to a character in the same window -- the heals it RECEIVED and the changes of its max HP (耐久)
	// -- so the per-hit list becomes a merged timeline. The decisions that have a right answer live here
	// (pure), because `Ui/OverlayUGUI.Rows.cs` cannot be compiled into the behaviour suite.

	/// <summary>What kind of record a timeline row is. The ORDER of the values IS the tie-break used when a
	/// hit, a heal and a max-HP change share a battle second: the hit first, then the restoration, then the
	/// state change -- so the row order is a stated decision rather than whatever the collection happened to
	/// produce.</summary>
	public enum TimelineKind
	{
		Dmg = 0,
		Heal = 1,
		MaxHp = 2,
	}

	/// <summary>R103: only 承伤明细 merges in heals and max-HP changes. 输出明细 answers the mirror question
	/// about DAMAGE dealt, and neither a heal received nor a max change is part of it.</summary>
	public static bool TimelineShowsExtras(bool taken) { return taken; }

	/// <summary>R103: one timeline row for a HEAL the unit received. `source` is the healer's display name
	/// (empty / "?" prints the same 未知来源 bucket a damage row uses); `self` marks a self-heal.</summary>
	public static string HealLine(int idx, string time, string source, long amount, bool self)
	{
		string src = (string.IsNullOrEmpty(source) || source == "?") ? UnknownSource : source;
		return idx + ". " + time + " ← " + src + "   回复 +" + amount.ToString("N0", CultureInfo.InvariantCulture)
			+ (self ? "   [自身]" : "");
	}

	/// <summary>R103: one timeline row for a MAX-HP change. The delta is SIGNED -- a max-HP DECREASE (a buff
	/// falling off) is a real change and must not be printed as a rise.</summary>
	public static string MaxHpLine(int idx, string time, int oldMax, int newMax)
	{
		int d = newMax - oldMax;
		return idx + ". " + time + "   上限 " + oldMax.ToString("N0", CultureInfo.InvariantCulture)
			+ " → " + newMax.ToString("N0", CultureInfo.InvariantCulture)
			+ "   (" + (d >= 0 ? "+" : "") + d.ToString("N0", CultureInfo.InvariantCulture) + ")";
	}

	/// <summary>R103: the heading above the merged timeline. 承伤明细 names all three record kinds it merges;
	/// 输出明细 keeps the plain 伤害 wording (it does not merge anything).</summary>
	public static string TimelineHeader(bool taken)
	{
		string tail = "(每页 20 秒;←/→ 翻页,滚轮/PgUp·PgDn 滚动)——";
		return taken ? ("—— 逐条承伤 / 回复 / 上限变化" + tail)
		             : ("—— 逐条" + AmountWord(taken) + tail);
	}
}
