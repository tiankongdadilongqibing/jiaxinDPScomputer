using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// R98: the VALUE annotation of one 攻击力 entry in the 增益 text.
///
/// WHY PER ENTRY, NOT PER ROW. The 增益 text prints one piece per APPLIED parameter entry
/// ("攻击力+100(参照当前物防0%)"), but the fold that attributes those entries groups them by the
/// (type,value) pair alone -- it deliberately drops the reference -- so ONE fold row can stand for two
/// entries (measured: a hit carrying both 物防100% and 魔防100% has one row whose `actual` is their SUM,
/// 162 + 210 = 372, while its label names only the first). A value attached to the ROW therefore cannot
/// answer "what did THIS entry give". The entries themselves are read one by one
/// (<see cref="AtkAddItem"/>), and each is resolved one by one, so the per-entry value is available even
/// though the per-entry row is not.
///
/// WHAT THE NUMBER IS. The hit's attack power is modelled as P = B*(1 + r/100) + a, where B is the base
/// attack power solved back out of P, r the signed sum of the Rate addends (percent) and a the signed sum
/// of the Actual addends. Removing ONE entry leaves B*(1 + (r - r_i)/100) + (a - a_i), so that entry's own
/// contribution is
///     Rate   : B * eff_i / 100
///     Actual : eff_i
/// where eff_i is the entry's EFFECTIVE magnitude -- the declared value times the referenced live stat
/// when it references one (<see cref="AtkAddItem.RefValue"/>), the declared value otherwise. Summed over
/// every entry this is exactly P - B; MEASURED on 3 exports of the live game (1.7.48, 711 probe rows):
/// 240 of 240 modellable rows satisfied it to within 0.5%, and the 48 rows that did not were refused by
/// the model's own guards, not by this arithmetic.
///
/// WHAT IT IS NOT. This is the entry's share of the hit's attack power -- NOT a marginal
/// "damage the unit would have lost without it", and NOT a multiplier. The same warning the fold's
/// log-share split carries applies here.
///
/// WHAT GETS NO NUMBER, AND WHY IT SAYS SO. A number is printed only when the model actually charged the
/// entry. Everything else carries an explicit marker instead of a plausible-looking figure -- the rule
/// this repository applies everywhere else:
///   * <see cref="Uncounted"/> -- the hit failed a model guard (P &lt;= a, 1 + r/100 &lt;= 0, B &lt;= 0),
///     or the entry is not Rate/Actual (Fixed), or its value is 0. Measured 6.8% of hits.
///   * <see cref="RefUnresolved"/> -- the entry references a live stat the resolver does not model
///     (ExistenceTime, CurrentPower: 21.3% of entries measured). The declared value IS what the model
///     charged, so it is printed, but it is a flat reading of a reference, and it says so.
///
/// TWO CAVEATS the caller must not hide:
///  1. P comes from the attack-START snapshot while the entries are read at HIT time. The 1.7.38 probe
///     found the two agreed on every sampled row, but that is a measurement, not a guarantee.
///  2. Rate entries are rounded individually for display, so their sum can differ from P - B by at most
///     one unit per Rate entry. Actual entries are exact.
///
/// Pure on purpose: the text is assembled inside `Composition/CompositionProbe.Chain.cs`, which the
/// behaviour suite does not compile, so the wording and the two verdicts live here where they can be
/// executed.
/// </summary>
public static class AtkAddValuePolicy
{
	/// <summary>The item has no derivable value. Not 0: 0 is a legal contribution.</summary>
	public const int NoValue = int.MinValue;

	/// <summary>The list separator the 增益 text has always used.</summary>
	public const string Sep = "、";

	/// <summary>Truncation marker. It is a MARKER, not an entry: it never takes a separator and is never
	/// annotated, which is what keeps a capped list from looking like a list that ended.</summary>
	public const string Ellipsis = "…";

	/// <summary>The entry was not charged by the model, so no value can be named.</summary>
	public const string Uncounted = "(未计入)";

	/// <summary>The value is the DECLARED one: the reference it multiplies was not resolved.</summary>
	public const string RefUnresolved = "(参照未解析)";

	/// <summary>The annotation prefix. Deliberately not "=" : the value is derived from a model of the
	/// hit, not read off it.</summary>
	public const string Approx = "≈";

	/// <summary>One signed value, in the raw form the rest of the 增益 text uses (no thousands
	/// separators -- "攻击力+100" is printed raw, and a comma here would read as a different grammar).</summary>
	public static string Signed(int delta)
	{
		if (delta >= 0) return "+" + delta.ToString(CultureInfo.InvariantCulture);
		// Negate in long space so int.MinValue cannot overflow. It is not a legal delta (NoValue is
		// filtered out before this point), but a formatter must not be the thing that throws.
		return "-" + (-(long)delta).ToString(CultureInfo.InvariantCulture);
	}

	/// <summary>The suffix for one entry. <paramref name="computable"/> false means the model never
	/// charged it; a computable value whose reference was not resolved still prints, with the marker.</summary>
	public static string Suffix(bool computable, int delta, bool refUnresolved)
	{
		if (!computable || delta == NoValue) return Uncounted;
		return Approx + Signed(delta) + (refUnresolved ? RefUnresolved : "");
	}

	/// <summary>Append the value to ONE 增益 piece, or return it unchanged when the piece has no
	/// structured twin -- every non-Power entry (贯通率, 会心率, 属性 ...) has none, and they must not
	/// acquire a number they never had.</summary>
	public static string Annotate(string piece, int itemIdx, IList<AtkAddItem> items, IList<int> values)
	{
		if (string.IsNullOrEmpty(piece)) return piece;
		if (string.Equals(piece, Ellipsis, StringComparison.Ordinal)) return piece;
		if (itemIdx < 0 || items == null || itemIdx >= items.Count) return piece;
		if (values == null || itemIdx >= values.Count) return piece + Uncounted;
		int d = values[itemIdx];
		AtkAddItem it = items[itemIdx];
		bool unres = it != null && !string.IsNullOrEmpty(it.RefType) && it.RefValue < 0;
		return piece + Suffix(d != NoValue, d, unres);
	}

	/// <summary>Join the collected pieces into the 增益 text, annotating every piece that has a structured
	/// twin. The pieces come from the SAME walk that filled <paramref name="items"/>, in the same order, so
	/// <paramref name="pieceItem"/> is the index of a piece's own item (or -1) -- one index, one item, and
	/// no way for a value to land on a neighbouring entry.</summary>
	public static string Join(IList<string> pieces, IList<int> pieceItem, IList<AtkAddItem> items, IList<int> values)
	{
		if (pieces == null || pieces.Count == 0) return "";
		var sb = new StringBuilder(180);
		int n = 0;
		for (int i = 0; i < pieces.Count; i++)
		{
			string p = pieces[i];
			if (string.IsNullOrEmpty(p)) continue;
			if (string.Equals(p, Ellipsis, StringComparison.Ordinal)) { sb.Append(Ellipsis); continue; }
			if (n > 0) sb.Append(Sep);
			int idx = (pieceItem != null && i < pieceItem.Count) ? pieceItem[i] : -1;
			sb.Append(Annotate(p, idx, items, values));
			n++;
		}
		return n == 0 ? "" : sb.ToString();
	}
}
