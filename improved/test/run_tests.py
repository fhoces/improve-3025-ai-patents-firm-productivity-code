"""Tests of the chain. python3 test/run_tests.py <made-up inputs with an effect> <made-up inputs with no effect>
      [--article <article text> --companion <companion text>] [--out <checks file>]

1. Footnote 15 conversion on the values the article prints (test/targets.tsv): the only place printed targets live.
2. Small hand-made cases: perpetual inventory, superlative index, frontier, names, weighted median.
3. Made-up files (test/make_fake.py): the link against the true link, the treated and excluded firms, and the
   recovery of the effect set in the generator (and of zero in a world with no effect).
4. Planted errors P1 to P5 (log/frozen.txt): each must make at least one test fail.
"""
import argparse, copy, json, os, sys
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "code"))
import chain  # noqa: E402

S0 = chain.load_settings(os.path.join(HERE, "..", "code", "settings.json"))


def unit_tests(plant=None):
    S = copy.deepcopy(S0)
    out = []
    # perpetual inventory: FA 100, 110, 120; depreciation 10, 11, 12 -> K 100, 110, 120; a gap restarts at FA
    q = pd.DataFrame({"id": ["a"] * 3 + ["b"] * 2, "year": [2011, 2012, 2013, 2011, 2013],
                      "FA": [100., 110., 120., 50., 70.], "DEP": [10., 11., 12., 5., 7.]})
    K = chain.capital(q, S)["K"].round(9).tolist()
    out.append(("PIM hand case", [100, 110, 120, 50, 70], K, K == [100, 110, 120, 50, 70]))
    # superlative index: one country-sector, two firms, two years; firm shares vary by year
    t = pd.DataFrame({"id": ["a", "a", "b", "b"], "year": [1, 2, 1, 2], "country": "X", "nace2": 1,
                      "lnY": [1.0, 1.2, 0.5, 0.4], "lnK": [2.0, 2.1, 1.0, 1.1], "lnL": [0.3, 0.4, 0.1, 0.0],
                      "share_y": [0.6, 0.8, 0.5, 0.5]})
    got = chain.mfp_index(t, "year" if plant == "P5" else "firm").sort_values(["id", "year"])["lnA"].values
    # by hand: s_a = 0.7, s_b = 0.5, s_sc = 0.6; s~_a = 0.65, s~_b = 0.55; means lnY 0.775, lnK 1.55, lnL 0.2
    exp = []
    for (y, k, l, s) in ((1.0, 2.0, 0.3, .65), (1.2, 2.1, 0.4, .65), (0.5, 1.0, 0.1, .55), (0.4, 1.1, 0.0, .55)):
        exp.append((y - .775) - (1 - s) * (k - 1.55) - s * (l - .2))
    out.append(("superlative index hand case", np.round(exp, 6).tolist(), np.round(got, 6).tolist(),
                bool(np.allclose(exp, got, atol=1e-9))))
    # frontier: 100 firms of one sector-year, ln MFP 0..99, two countries (even, odd)
    f = pd.DataFrame({"id": range(100), "lnA": np.arange(100.0), "nace2": 1, "year": 1,
                      "country": ["E" if i % 2 == 0 else "O" for i in range(100)]})
    fr = chain.frontiers(f, S, by_all=(plant == "P4"))
    g = float(fr["front_g"].iloc[0])
    nE = float(fr.loc[fr["country"] == "E", "front_n"].iloc[0])
    # global: 95th percentile 94.05, top firms 95..99, median 97; national E: 0,2,..,98, p95 = 93.1, top 94..98 -> 96
    out.append(("frontier hand case (global, national E)", [97.0, 96.0], [g, nE], g == 97.0 and nE == 96.0))
    # names
    h = chain.harmonise("Ölvent-Technik GmbH & Co. KG", set(S["legal_forms_and_stopwords"]))
    out.append(("name harmonised", "OLVENT TECHNIK", h, h == "OLVENT TECHNIK"))
    wm = float(chain.wmedian(np.array([1., 2., 3., 10.]), np.array([1., 1., 1., 5.])))
    out.append(("weighted median", 10.0, wm, wm == 10.0))
    c = chain.norm_code("H99Z   3/08"), chain.norm_code("Y98R009/16"), chain.norm_code("Y98S030")
    out.append(("code normalisation", ("H99Z3/08", "Y98R9/16", "Y98S30"), c, c == ("H99Z3/08", "Y98R9/16", "Y98S30")))
    return out


def conversion_tests():
    t = pd.read_csv(os.path.join(HERE, "targets.tsv"), sep="\t")
    out = []
    for _, r in t.iterrows():
        v = float(chain.convert(r["delta"], r["gap"]))
        digits = len(str(r["printed"]).split(".")[1]) if "." in str(r["printed"]) else 0
        ok = round(v, digits) == float(r["printed"]) and abs(v - r["printed"]) <= 0.04 * abs(r["printed"])
        out.append((f"conversion: {r['what']}", r["printed"], round(v, 3), ok))
    return out


def made_up_tests(fake_a, fake_0, plant=None):
    S = copy.deepcopy(S0)
    out = []
    truth = json.load(open(fake_a.rstrip("/") + "-truth.json"))
    ra = chain.run(fake_a, S, plant=plant)
    L = ra["link"]
    got = {f"{n}|{c}": i for n, c, i in zip(L["app_name"], L["app_country"], L["id"])}
    pairs_true, pairs_got = set(truth["link"].items()), set(got.items())
    drop = set(S["legal_forms_and_stopwords"])
    base = pd.read_csv(os.path.join(fake_a, S["orbis"]["file"]), dtype=str, keep_default_na=False)
    hname = {i: chain.harmonise(n, drop) for i, n in zip(base[S["orbis"]["id"]], base[S["orbis"]["name"]])}
    same = {(k, v) for k, v in pairs_true if chain.harmonise(k.rsplit("|", 1)[0], drop) == hname.get(v)}
    out.append(("link: true pairs with the same harmonised name all found", len(same), len(same & pairs_got),
                same <= pairs_got))
    out.append(("INFO link: all true pairs found (names with a letter dropped need the 2-gram step)",
                len(pairs_true), len(pairs_true & pairs_got), None))
    out.append(("link: pairs not in the truth", 0, len(pairs_got - pairs_true), not (pairs_got - pairs_true)))
    d = ra["lpframe"]
    smp = chain.lp_sample(d, S, plant)
    wrong = int(((smp["g"].notna()) & (smp["dAI"] != 1)).sum())
    out.append(("LP-DiD sample: treated firms only at their event year", 0, wrong, wrong == 0))
    st = ra["status"]
    tr = set(st.loc[st["treated"], "id"])
    out.append(("treated firms are made-up AI firms only", 0, len(tr - set(truth["ai_firms"])),
                tr <= set(truth["ai_firms"])))
    firms = set(ra["lpframe"]["id"])
    bad = firms & set(truth["excluded_from_pool"])
    out.append(("robotics and pre-2011 AI firms not in the sample", 0, len(bad), not bad))
    lp = ra["lp"].set_index("h")
    e, pp, pr = truth["effect"], lp.loc["pooled post"], lp.loc["pooled pre"]
    out.append(("recovery: pooled post within 2 s.e. of the generator's effect", e,
                f"{pp['coef']:.4f} ({pp['se']:.4f})", abs(pp["coef"] - e) <= 2 * pp["se"]))
    out.append(("recovery: pooled pre within 2 s.e. of 0", 0, f"{pr['coef']:.4f} ({pr['se']:.4f})",
                abs(pr["coef"]) <= 2 * pr["se"]))
    out.append(("collinear leads and lags dropped, event kept", "AI_m1;AI;AI_p1", ";".join(pp["dropped"]),
                set(pp["dropped"]) == {"AI_m1", "AI", "AI_p1"}))
    r0 = chain.run(fake_0, S, plant=plant)
    p0 = r0["lp"].set_index("h").loc["pooled post"]
    out.append(("no-effect world: pooled post within 2 s.e. of 0", 0, f"{p0['coef']:.4f} ({p0['se']:.4f})",
                abs(p0["coef"]) <= 2 * p0["se"]))
    S1 = copy.deepcopy(S); S1["pmd"] = "1"
    p1 = chain.run(fake_0, S1, plant=plant)["lp"].set_index("h").loc["pooled post"]
    out.append(("INFO no-effect world, base = ln MFP at t-1 (pmd = 1), pooled post", 0,
                f"{p1['coef']:.4f} ({p1['se']:.4f})", None))
    sing = r0["lp"][r0["lp"]["h"].map(lambda h: not isinstance(h, str))]
    okk = bool((sing["coef"].abs() <= 2 * sing["se"]).all())
    out.append(("no-effect world: every single-year estimate within 2 s.e. of 0", 0,
                " ".join(f"{c:.3f}" for c in sing["coef"]), okk))
    return out


def real_text_tests(article, companion):
    out = []
    ai = chain.ai_codes_from_article(article)
    out.append(("article text: AI symbols read from Tables A.1 to A.4", "> 100", len(ai), len(ai) > 100))
    rob = chain.robot_codes_from_companion(companion)
    out.append(("companion text: robotics symbols read from Table A.1", "> 10", len(rob), len(rob) > 10))
    return out


def fmt(rows):
    return "\n".join(f"{'INFO' if ok is None else 'PASS' if ok else 'FAIL'}\t{name}\texpected {exp}\tgot {got}"
                     for name, exp, got, ok in rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fake_a"); ap.add_argument("fake_0")
    ap.add_argument("--article"); ap.add_argument("--companion")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out", "checks.txt"))
    a = ap.parse_args()
    clean = unit_tests() + conversion_tests() + made_up_tests(a.fake_a, a.fake_0)
    if a.article and a.companion:
        clean += real_text_tests(a.article, a.companion)
    lines = ["CLEAN CODE", fmt(clean), "", "PLANTED ERRORS (each must make at least one test fail)"]
    for p, what in (("P1", "treated firms' later years kept as controls"), ("P2", "base at t, not before t"),
                    ("P3", "name link without country"), ("P4", "frontier = median of all firms"),
                    ("P5", "labour share by firm-year, not averaged")):
        rows = unit_tests(p) + made_up_tests(a.fake_a, a.fake_0, plant=p)
        failed = [n for n, _, _, ok in rows if ok is not None and not ok]
        clean_failed = {n for n, _, _, ok in clean if ok is not None and not ok}
        new = [n for n in failed if n not in clean_failed]
        lines.append(f"{'CAUGHT' if new else 'MISSED'}\t{p} {what}\tnew failures: {'; '.join(new) if new else 'none'}")
    txt = "\n".join(lines) + "\n"
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
