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

	/// <summary>How many absorb rows the block prints before it caps. The list is short by construction (at
	/// most one row per 200 ms sample), so this only ever bites on a pathologically long shield.</summary>
	public const int AbsorbMaxRows = 60;

	/// <summary>
	/// The block header. The provenance is part of the title on purpose, and so is the TOTAL.
	///
	/// R95's first cut paged this block with the per-hit list above it, which was wrong: a unit whose shield
	/// was hit 12 times printed "本页 3/共 12 条" on page 1, and a unit whose hits all fell on a later page
	/// printed NOTHING AT ALL -- measured 2026-10-11 (quest 411001): メアリー's 5 absorbs all sit at
	/// t=77.5..94.4 s, so the first page showed no block, which reads as "the feature is broken" rather than
	/// "scroll right". The absorbs are not events of the paged list and are not filtered by F7, so they are
	/// shown whole.
	/// </summary>
	public static string AbsorbBlockTitle(int total, int absorbedTotal)
	{
		return "—— 护盾吸收(采样推得;共 " + total.ToString(CultureInfo.InvariantCulture)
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
	/// turned the shield off, where the value means nothing).</summary>
	public static string AbsorbLine(int idx, string time, int amount, bool ended, int? remaining)
	{
		string tail = ended
			? "   护盾结束(可能为吸收,也可能为到期)"
			: (remaining.HasValue ? "   余 " + remaining.Value.ToString("N0", CultureInfo.InvariantCulture) : "");
		return idx + ". " + time + "   护盾 -" + amount.ToString("N0", CultureInfo.InvariantCulture)
			+ tail + "   (来源不可读)";
	}

	/// <summary>What 承伤明细 prints when no hit LANDED on the unit. R95: a unit whose shield ate everything
	/// is not "a unit nothing happened to", so the wording has to say which of the two it is.</summary>
	public static string NoTakenLine(bool hasAbsorbs, int absorbCount)
	{
		if (hasAbsorbs)
			return "(该角色本场没有落地的受击事件;护盾吸收了 " + absorbCount.ToString(CultureInfo.InvariantCulture) + " 次,见下)";
		return "(该角色本场没有受击事件)";
	}
}
