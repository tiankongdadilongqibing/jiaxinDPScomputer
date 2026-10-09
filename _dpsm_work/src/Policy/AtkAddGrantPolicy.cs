using System.Collections.Generic;

namespace DpsMeter;

/// <summary>One unit that DECLARES an 攻击力加算, as the grant matcher needs to see it.</summary>
public struct AtkAddDeclarer
{
	public int Key;
	public string Name;
	public int Team;
}

/// <summary>
/// R89 (方案B): who actually GRANTED a team-wide 攻击力加算.
///
/// WHY THIS CANNOT BE READ OFF THE HIT. For a "編成時、味方全員に付与" grant the game writes
/// `ParamData.Owner` = the HOLDER, and `BuffParam.m_owner` agrees (measured on the 1.7.38 probe: the
/// 現在物理/魔法防御100% + 現在耐久4% triple carried by five different teammates all reported the
/// holder on BOTH owner channels). The only surviving evidence is the LOADOUT: some unit's ability
/// declares exactly that (type, value, reference) triple.
///
/// WHY THE TEAM SCOPE IS THE WHOLE POINT. The corpus contains mirror battles, where the same unit
/// fights on both sides; without the scope the 現在物理防御100% triple has two declarers and the match
/// would be ambiguous. With it, every one of the eight runtime keys observed in that battle resolved to
/// a SINGLE declarer (measured; 15,519 instances of the モネモネ triple).
///
/// WHAT IT REFUSES. No declarer, or more than one on the holder's team, returns null -- the caller then
/// falls back to the holder, which is the pre-R89 reading. A wrong attribution must never be the way a
/// mapping error shows up; a fallback is.
///
/// Pure on purpose (no Unity, no IL2CPP, no BattleSession): the whole verdict is compiled into the
/// behaviour suite, so a reader can hold it to the corpus instead of trusting a comment.
/// </summary>
internal static class AtkAddGrantPolicy
{
	/// <summary>The name of the single unit on the holder's team that declares one of these runtime keys
	/// (<paramref name="declKeys"/> is comma separated, exactly what <c>AtkAddRow.DeclKeys</c> carries),
	/// or null when there is none or more than one -- never a pick.</summary>
	public static string Match(string declKeys, int holderKey,
	                           IDictionary<int, int> teamOf,
	                           IDictionary<string, List<AtkAddDeclarer>> declOf)
	{
		if (string.IsNullOrEmpty(declKeys) || teamOf == null || declOf == null) return null;
		int team;
		if (!teamOf.TryGetValue(holderKey, out team)) return null;
		int foundKey = 0;
		string foundName = null;
		string[] parts = declKeys.Split(',');
		for (int i = 0; i < parts.Length; i++)
		{
			List<AtkAddDeclarer> l;
			if (!declOf.TryGetValue(parts[i], out l) || l == null) continue;
			for (int j = 0; j < l.Count; j++)
			{
				if (l[j].Team != team) continue;
				if (foundKey == 0) { foundKey = l[j].Key; foundName = l[j].Name; }
				else if (foundKey != l[j].Key) return null;   // ambiguous within the team
			}
		}
		return foundName;
	}
}
