using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>One 攻击力 entry as it was read off the attacker at the moment of the hit. A copy of the fields
/// the probe needs, so the probe never holds a game object past the call that read it.</summary>
public sealed class AtkAddProbeItem
{
	public string Type = "";
	public int Value;
	public string RefType = "";
	public int RefParam;

	/// <summary>ParamData.Owner as read. MEASURED to be the giver for a normal grant, but the HOLDER for a
	/// team-wide 編成時 grant -- which is the whole reason this probe exists, so it is exported verbatim.</summary>
	public string Owner = "";
	public int OwnerKey;
}

/// <summary>
/// R88 探针: one damage event's attack-power evidence, captured at the two moments that can disagree.
///
/// WHY TWO SETS OF STATS. The plugin PUBLISHES <see cref="Power"/> from the attack-START snapshot
/// (CompositionProbe.SnapshotPowerFor), while the addend list is read at HIT time. A team-wide grant of the
/// shape "現在耐久の4% + 現在物理/魔法防御の100% を攻撃力に加算" is a COEFFICIENT times a LIVE stat, so
/// which moment the game used decides what the addend actually was -- and until this probe there was no
/// reading that could tell the two apart. Recording the attacker's 耐久/物防/魔防 at BOTH moments means
/// one battle answers it: whichever set reproduces <see cref="Power"/> is the basis, and if neither does,
/// the basis is somewhere this probe does not reach (which is itself the answer).
///
/// -1 MEANS UNREADABLE, never 0. 0 is a real value for 防御, so a failed read must not be able to
/// masquerade as a measurement -- the same rule every other per-hit measurement in this plugin follows.
/// </summary>
public sealed class AtkAddProbeRow
{
	public double T;
	public int AtkKey;
	public string Atk = "";

	/// <summary>The figure the plugin publishes as 攻击力 for this hit (attack-start snapshot).</summary>
	public int Power;

	/// <summary>Attacker's 耐久 / 物防 / 魔防 at ATTACK START (the moment <see cref="Power"/> was taken).</summary>
	public int SnapLife = -1, SnapDef = -1, SnapMdef = -1;

	/// <summary>Attacker's 耐久 / 物防 / 魔防 at HIT TIME (the moment the addends were read).</summary>
	public int LiveLife = -1, LiveDef = -1, LiveMdef = -1;

	public readonly List<AtkAddProbeItem> Items = new List<AtkAddProbeItem>();
}

/// <summary>
/// R88: the bounded store behind the probe. Pure on purpose (no Unity, no IL2CPP, no Plugin), so the
/// sampling rule and the JSON bytes are executed by the behaviour suite instead of being eyeballed --
/// R80 shipped a section whose writer produced unquoted strings and no compiled test could see it.
///
/// SAMPLING. A long battle produces thousands of hits and the export must not grow without bound, but a
/// sample that is all one unit is useless. So the store keeps at most <see cref="MaxRows"/> rows AND at
/// most <see cref="MaxPerSig"/> per signature (attacker key + the addend label), which spreads the sample
/// across the different (giver, addend) combinations that actually occurred. Every refusal is counted, so
/// "the sample is empty" and "the sample is full of one unit" can never look alike.
///
/// THIS CHANGES NO PUBLISHED NUMBER. It only reads. Nothing in the contribution model consumes it.
/// </summary>
public static class AtkAddProbe
{
	public const int MaxRows = 256;
	public const int MaxPerSig = 16;

	/// <summary>Hits that carried at least one 攻击力 addend (the population the probe is about).</summary>
	public static int Hits;

	/// <summary>Rows actually kept.</summary>
	public static int Kept;

	/// <summary>Hits dropped because the row budget or the per-signature budget was full.</summary>
	public static int Dropped;

	/// <summary>Hits where the attacker's ATTACK-START stats could not be read (all three -1).</summary>
	public static int SnapMiss;

	/// <summary>Hits where the attacker's HIT-TIME stats could not be read (all three -1).</summary>
	public static int LiveMiss;

	private static readonly List<AtkAddProbeRow> _rows = new List<AtkAddProbeRow>(MaxRows);
	private static readonly Dictionary<string, int> _perSig = new Dictionary<string, int>();

	/// <summary>Read-only view for the export. Never null; empty before the first hit.</summary>
	public static IList<AtkAddProbeRow> Rows { get { return _rows; } }

	public static void Reset()
	{
		Hits = 0; Kept = 0; Dropped = 0; SnapMiss = 0; LiveMiss = 0;
		_rows.Clear();
		_perSig.Clear();
	}

	/// <summary>
	/// Record one hit. <paramref name="items"/> is the attacker's 攻击力 list as read at hit time; the row
	/// is dropped (and counted) when it carries none, because the probe is about addends.
	/// </summary>
	public static void Note(double t, int atkKey, string atkName, int power,
	                        int snapLife, int snapDef, int snapMdef,
	                        int liveLife, int liveDef, int liveMdef,
	                        IList<AtkAddItem> items)
	{
		if (items == null || items.Count == 0) return;
		Hits++;
		if (snapLife < 0 && snapDef < 0 && snapMdef < 0) SnapMiss++;
		if (liveLife < 0 && liveDef < 0 && liveMdef < 0) LiveMiss++;

		var row = new AtkAddProbeRow
		{
			T = t, AtkKey = atkKey, Atk = atkName ?? "", Power = power,
			SnapLife = snapLife, SnapDef = snapDef, SnapMdef = snapMdef,
			LiveLife = liveLife, LiveDef = liveDef, LiveMdef = liveMdef,
		};
		var sb = new StringBuilder(48);
		sb.Append(I(atkKey)).Append('|');
		for (int i = 0; i < items.Count; i++)
		{
			AtkAddItem it = items[i];
			if (it == null) continue;
			var pi = new AtkAddProbeItem
			{
				Type = it.Type ?? "", Value = it.Value,
				RefType = it.RefType ?? "", RefParam = it.RefParam,
				Owner = it.Owner ?? "", OwnerKey = it.OwnerKey,
			};
			row.Items.Add(pi);
			sb.Append(pi.Type).Append('+').Append(I(pi.Value));
			if (pi.RefType.Length > 0) sb.Append("/ref").Append(pi.RefType).Append(I(pi.RefParam));
			sb.Append(',');
		}
		if (row.Items.Count == 0) return;
		string sig = sb.ToString();

		int seen;
		_perSig.TryGetValue(sig, out seen);
		if (_rows.Count >= MaxRows || seen >= MaxPerSig) { Dropped++; return; }
		_perSig[sig] = seen + 1;
		_rows.Add(row);
		Kept++;
	}

	/// <summary>The section's JSON. Written here (not in the impure caller) so the bytes are parseable by
	/// the suite; see the class comment for why that is not a style choice.</summary>
	public static void AppendJson(StringBuilder sb)
	{
		sb.Append('{');
		sb.Append("\"hits\":").Append(I(Hits));
		sb.Append(",\"kept\":").Append(I(Kept));
		sb.Append(",\"dropped\":").Append(I(Dropped));
		sb.Append(",\"snapMiss\":").Append(I(SnapMiss));
		sb.Append(",\"liveMiss\":").Append(I(LiveMiss));
		sb.Append(",\"maxPerSig\":").Append(I(MaxPerSig));
		sb.Append(",\"rows\":[");
		for (int i = 0; i < _rows.Count; i++)
		{
			if (i > 0) sb.Append(',');
			AtkAddProbeRow r = _rows[i];
			sb.Append("{\"t\":").Append(F(r.T));
			sb.Append(",\"atkKey\":").Append(I(r.AtkKey));
			sb.Append(",\"atk\":\"").Append(JsonText.Str(r.Atk)).Append('"');
			sb.Append(",\"power\":").Append(I(r.Power));
			sb.Append(",\"snapLife\":").Append(I(r.SnapLife));
			sb.Append(",\"snapDef\":").Append(I(r.SnapDef));
			sb.Append(",\"snapMdef\":").Append(I(r.SnapMdef));
			sb.Append(",\"liveLife\":").Append(I(r.LiveLife));
			sb.Append(",\"liveDef\":").Append(I(r.LiveDef));
			sb.Append(",\"liveMdef\":").Append(I(r.LiveMdef));
			sb.Append(",\"items\":[");
			for (int j = 0; j < r.Items.Count; j++)
			{
				if (j > 0) sb.Append(',');
				AtkAddProbeItem it = r.Items[j];
				sb.Append("{\"type\":\"").Append(JsonText.Str(it.Type)).Append('"');
				sb.Append(",\"value\":").Append(I(it.Value));
				sb.Append(",\"refType\":\"").Append(JsonText.Str(it.RefType)).Append('"');
				sb.Append(",\"refParam\":").Append(I(it.RefParam));
				sb.Append(",\"owner\":\"").Append(JsonText.Str(it.Owner)).Append('"');
				sb.Append(",\"ownerKey\":").Append(I(it.OwnerKey)).Append('}');
			}
			sb.Append("]}");
		}
		sb.Append("]}");
	}

	private static string I(int v)
	{
		return v.ToString(CultureInfo.InvariantCulture);
	}

	/// <summary>Two decimals, invariant -- the same shape the event timeline uses for `t`.</summary>
	private static string F(double v)
	{
		return v.ToString("0.##", CultureInfo.InvariantCulture);
	}
}
