"""Made-up input files in the layout of the real ones (ORBIS wide export, REGPAT pipe files, Eurostat TSV,
OECD PPP csv, a text with the article's Table A.1 to A.4 layout, a text with the companion's Table A.1 layout).

python3 test/make_fake.py <out folder> [--effect 0.25] [--seed 7]

The effect is a number set here for the tests, not a number of the study. Nothing in these files comes from the
authors' data. The true applicant-to-firm link is written to <out folder>/../<name>-truth.json, outside the inputs.
"""
import argparse, json, os
import numpy as np
import pandas as pd

C = ["AT", "BE", "CZ", "DE", "DK", "ES", "FI", "FR", "GB", "IE", "IT", "NL", "PL", "PT", "SE"]
ISO3 = {"AT": "AUT", "BE": "BEL", "CZ": "CZE", "DE": "DEU", "DK": "DNK", "ES": "ESP", "FI": "FIN", "FR": "FRA",
        "GB": "GBR", "IE": "IRL", "IT": "ITA", "NL": "NLD", "PL": "POL", "PT": "PRT", "SE": "SWE"}
EU = {"GB": "UK"}
SECT = [10, 20, 22, 25, 26, 27, 28, 29, 46, 58, 62, 63, 70, 71, 72]
A64 = {10: "C10-C12", 20: "C20", 22: "C22_C23", 25: "C24_C25", 26: "C26", 27: "C27", 28: "C28", 29: "C29_C30",
       46: "G46", 58: "J58", 62: "J62_J63", 63: "J62_J63", 70: "M69_M70", 71: "M71", 72: "M72"}
LEGAL = {"DE": "GmbH", "AT": "GmbH", "FR": "SAS", "IT": "S.p.A.", "ES": "S.L.", "GB": "Ltd", "IE": "Limited",
         "NL": "B.V.", "BE": "NV", "SE": "AB", "FI": "Oy", "DK": "ApS", "PL": "Sp. z o.o.", "PT": "Lda", "CZ": "s.r.o."}
SYL = ["tek", "nova", "lum", "ver", "gal", "dyn", "sol", "mar", "tri", "kor", "pix", "ana", "bel", "sen", "rob",
       "ion", "qua", "zen", "fer", "lio", "mag", "net", "ord", "pra", "sig", "tal", "uni", "vox", "wel", "xer"]
YEARS = list(range(2011, 2020))


def made_up_codes(rng, n, groups):
    out = set()
    while len(out) < n:
        g = groups[rng.integers(len(groups))]
        out.add(f"{g}{rng.integers(1, 30)}/{rng.integers(0, 99):02d}")
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--effect", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--pool", type=int, default=3000)
    ap.add_argument("--ai", type=int, default=240)
    ap.add_argument("--selection", type=float, default=0.30, help="higher permanent productivity of AI firms")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)

    ai_codes = made_up_codes(rng, 60, ["G06N", "G06F", "G05B", "B61L", "G06T", "A61B", "G10L"])
    rob_codes = ["Y98R9/16", "Y98R9/20", "Y98R11/0005", "Y98S30", "Y98T1/02"]   # made up, in the layout of the companion's Table A.1
    other_codes = made_up_codes(rng, 30, ["A61K", "H01L", "C07D", "F16H", "B65D"])

    # ---- firms
    names = set()

    def new_name():
        while True:
            n = "".join(rng.choice(SYL, size=rng.integers(2, 4))).capitalize()
            n += " " + rng.choice(["Systems", "Industrie", "Solutions", "Technik", "Group", "Labs", "Werke", "Data"])
            if n not in names:
                names.add(n); return n

    kinds = (["pool"] * a.pool + ["ai"] * a.ai + ["rob"] * 40 + ["other_pat"] * 60 + ["ai_pre2011"] * 20)
    F = []
    for i, k in enumerate(kinds):
        c = C[rng.integers(len(C))]
        s2 = SECT[rng.integers(len(SECT))] if k == "pool" else rng.choice([26, 28, 62, 63, 72, 71, 29])
        F.append({"kind": k, "country": c, "nace2": int(s2), "base": new_name(), "bvd": f"{c}{rng.integers(1e8, 1e9)}"})
    F = pd.DataFrame(F)
    # homonyms: pool firms in another country that carry the same name as an AI firm (trap for a link without country)
    ai_idx = F.index[F["kind"] == "ai"][:15]
    hom = F.loc[ai_idx].copy()
    hom["kind"] = "homonym"
    hom["country"] = [C[(C.index(c) + 3) % len(C)] for c in hom["country"]]
    hom["bvd"] = [f"{c}{rng.integers(1e8, 1e9)}" for c in hom["country"]]
    F = pd.concat([F, hom], ignore_index=True)
    n = len(F)
    F["name"] = [f"{b} {LEGAL[c]}" for b, c in zip(F["base"], F["country"])]
    F["city"] = [f"{rng.choice(SYL).capitalize()}burg" for _ in range(n)]
    F["postcode"] = [str(rng.integers(10000, 99999)) for _ in range(n)]
    hom_rows = F.index[F["kind"] == "homonym"]
    F.loc[hom_rows, "city"] = F.loc[ai_idx, "city"].values      # same city name: the location check cannot tell them apart
    is_ai = F["kind"] == "ai"
    F["g"] = np.where(is_ai, rng.choice(YEARS, size=n, p=[.06, .12, .14, .14, .14, .14, .12, .08, .06]), np.nan)
    F["inc"] = np.where(is_ai, rng.integers(1995, 2012, n), rng.integers(1950, 2016, n))
    F["a"] = rng.normal(0, 0.45, n) + np.where(is_ai, a.selection, 0.0)        # selection on productivity
    F["lnL0"] = np.clip(rng.normal(1.8, 1.4, n) + np.where(is_ai, -0.3, 0), 0, 9)
    F["k"] = rng.normal(3.0, 0.6, n)
    F["s"] = rng.uniform(0.45, 0.85, n)
    sc_eff = {(c, s): rng.normal(0, 0.3) for c in C for s in SECT}
    yr_eff = {y: 0.01 * (y - 2011) + rng.normal(0, 0.02) for y in YEARS}

    # ---- prices
    infl_a64 = {(c, code): rng.uniform(0.005, 0.03) for c in C for code in sorted(set(A64.values()))}
    infl = {(c, s): infl_a64[(c, A64[s])] for c in C for s in SECT}   # one price index per published aggregate
    pva = {(c, s, y): 100 * (1 + infl[(c, s)]) ** (y - 2015) for c in C for s in SECT for y in YEARS}
    pk = {(c, s, y): 100 * (1 + infl[(c, s)] * 0.6) ** (y - 2015) for c in C for s in SECT for y in YEARS}

    rows, cols = [], {}
    for i, f in F.iterrows():
        u, lnL = 0.0, f["lnL0"]
        r = {"Mark": i + 1, "Company name Latin alphabet": f["name"], "BvD ID number": f["bvd"],
             "Country ISO code": f["country"], "City": f["city"],
             "Postcode": f["postcode"] if rng.random() > 0.05 else "n.a.",
             "NACE Rev. 2, core code (4 digits)": f"{f['nace2']:02d}{rng.integers(10, 99)}",
             "Date of incorporation": f"{rng.integers(1, 28):02d}/{rng.integers(1, 12):02d}/{int(f['inc'])}"}
        entry = max(2011, int(f["inc"])) if rng.random() > 0.08 else int(rng.integers(2011, 2016))
        fa_prev = None
        for y in YEARS:
            u = 0.5 * u + rng.normal(0, 0.08)
            lnL = lnL + rng.normal(0.01, 0.08)
            treated = f["kind"] == "ai" and y >= f["g"]
            lnA = f["a"] + u + yr_eff[y] + (a.effect if treated else 0.0)
            lnK = lnL + f["k"] + rng.normal(0, 0.15)
            s_it = min(0.95, max(0.2, f["s"] + rng.normal(0, 0.04)))
            lnY = sc_eff[(f["country"], f["nace2"])] + lnA + f["s"] * lnL + (1 - f["s"]) * lnK
            key = (f["country"], f["nace2"], y)
            va = np.exp(lnY) * pva[key] / 100
            fa = np.exp(lnK) * pk[key] / 100
            dep = (fa_prev if fa_prev else fa) * rng.uniform(0.06, 0.14)
            fa_prev = fa
            vals = {"Number of employees": round(np.exp(lnL)), "Added value th EUR": round(va, 1),
                    "Fixed assets th EUR": round(fa, 1), "Depreciation & Amortization th EUR": round(dep, 1),
                    "Costs of employees th EUR": round(s_it * va, 1)}
            for k2, v in vals.items():
                miss = y < entry or rng.random() < 0.03
                r[f"{k2} {y}"] = "n.a." if miss else (str(int(v)) if k2 == "Number of employees" else f"{v:.1f}")
        rows.append(r)
    orb = pd.DataFrame(rows)
    orb.to_csv(os.path.join(a.out, "orbis.csv"), index=False)

    # ---- REGPAT applicants and classes
    app, cls, truth = [], [], {}
    aid = 400000000

    def variant(f):
        b = f["base"]
        r = rng.random()
        if r < 0.3:
            nm = b.upper() + " " + LEGAL[f["country"]].upper().replace(".", "")
        elif r < 0.55:
            nm = b + ", " + LEGAL[f["country"]]
        elif r < 0.7 and len(b) > 8:                     # one letter dropped: only the 2-gram step finds it
            j = int(rng.integers(2, len(b) - 3)); nm = b[:j] + b[j + 1:] + " " + LEGAL[f["country"]]
        else:
            nm = f["name"]
        return nm

    def add_apps(f, years, codes, link=True):
        nonlocal aid
        nm = variant(f)
        for y in years:
            aid += 1
            app.append({"app_nbr": len(app) + 1, "appln_id": aid, "app_name": nm, "address": f"{rng.integers(1, 200)} Strasse",
                        "city": f["city"], "postal_code": f["postcode"] if rng.random() > 0.1 else "",
                        "reg_code": f"{f['country']}xxx", "ctry_code": f["country"], "reg_share": 1, "app_share": 1})
            for c in rng.choice(codes, size=rng.integers(1, 3), replace=False):
                c = str(c)
                cls.append({"appln_id": aid, "prio_year": y - int(rng.integers(0, 2)), "app_year": y,
                            "cpc": c[:4] + "   " + c[4:]})
        if link:
            truth[f"{nm}|{f['country']}"] = f["bvd"]

    for _, f in F.iterrows():
        if f["kind"] == "ai":
            g = int(f["g"])
            later = [y for y in YEARS if y > g]
            yrs = [g] + list(rng.choice(later, size=min(len(later), int(rng.integers(0, 3))), replace=False))
            add_apps(f, yrs, ai_codes)
        elif f["kind"] == "rob":
            add_apps(f, [int(rng.integers(2009, 2020))], rob_codes)
        elif f["kind"] == "other_pat":
            add_apps(f, [int(rng.integers(2009, 2020))], other_codes)
        elif f["kind"] == "ai_pre2011":
            add_apps(f, [int(rng.integers(2005, 2011)), int(rng.integers(2012, 2020))], ai_codes)
    for j in range(30):                                   # applicants outside Europe: never linked
        aid += 1
        app.append({"app_nbr": len(app) + 1, "appln_id": aid, "app_name": f"Foreign {j} Inc", "address": "Main St",
                    "city": "Springfield", "postal_code": "", "reg_code": "US", "ctry_code": "US", "reg_share": 1,
                    "app_share": 1})
        cls.append({"appln_id": aid, "prio_year": 2015, "app_year": 2015, "cpc": ai_codes[0][:4] + "   " + ai_codes[0][4:]})
    pd.DataFrame(app).to_csv(os.path.join(a.out, "202101_EPO_App_reg.txt"), sep="|", index=False)
    pd.DataFrame(cls).to_csv(os.path.join(a.out, "202101_EPO_CPC.txt"), sep="|", index=False)

    # ---- texts in the layout of the article's appendix and of the companion's Table A.1 (made-up symbols)
    with open(os.path.join(a.out, "article.txt"), "w") as f:
        f.write("Made-up text in the layout of the article's appendix.\n")
        for t, chunk in enumerate(np.array_split(np.array(ai_codes), 4), start=1):
            f.write(f"Table A.{t}\nAI-related CPC classes.\nSource: made up.\n#\nCPC class\nSector\n")
            for k, c in enumerate(chunk, start=1):
                f.write(f"{k}\n{c}\nVehicles, Analytics, Hardware\n")
            f.write(f"Journal page\n{15 + t}\n")
        f.write("Table A.5\nDistribution by country\nDE\n12/24\n")
    with open(os.path.join(a.out, "companion-d51.txt"), "w") as f:
        f.write("Made-up text in the layout of the companion report.\n"
                "Table A.1 List of CPC and IPC classes used to identify robots-related patent \napplications \nCPC \nIPC \n")
        for c in rob_codes:
            f.write(c + " \n")
        f.write("Y98R009/16 \nY98T001/02 \nThe string matching approach \nmore text 1/2\n")

    # ---- Eurostat price indices and SBS employment, OECD PPP
    hdr = "freq,unit,nace_r2,na_item,geo\\TIME_PERIOD"
    lines = [hdr + "\t" + "\t".join(f"{y} " for y in YEARS)]
    done = set()
    for c in C:
        for s in SECT:
            code = A64[s]
            if (c, code) in done:
                continue
            done.add((c, code))
            for item, P in (("B1G", pva), ("P51G", pk)):
                vals = [f"{P[(c, s, y)]:.1f}" + (" p" if y == 2019 else "") for y in YEARS]
                lines.append(f"A,PD15_EUR,{code},{item},{EU.get(c, c)}\t" + "\t".join(vals))
    open(os.path.join(a.out, "nama_10_a64.tsv"), "w").write("\n".join(lines) + "\n")

    def cls_of(e):
        return "0-9" if e <= 9 else "10-19" if e <= 19 else "20-49" if e <= 49 else "50-249" if e <= 249 else "GE250"
    long = []
    for y in YEARS:
        e = pd.to_numeric(orb[f"Number of employees {y}"], errors="coerce")
        d = pd.DataFrame({"c": orb["Country ISO code"], "s": orb["NACE Rev. 2, core code (4 digits)"].str[:2], "e": e}).dropna()
        d["z"] = d["e"].map(cls_of)
        d = d.groupby(["c", "s", "z"])["e"].sum().reset_index()
        d["y"] = y
        long.append(d)
    long = pd.concat(long)
    long["v"] = long["e"] * rng.uniform(1.5, 5, len(long))
    wide = long.pivot_table(index=["c", "s", "z"], columns="y", values="v").reset_index()
    lines = ["freq,indic_sb,nace_r2,size_emp,geo\\TIME_PERIOD\t" + "\t".join(f"{y} " for y in YEARS)]
    for _, r in wide.iterrows():
        sec = A64[int(r["s"])][0] + r["s"]
        vals = [(f"{r[y]:.0f}" if np.isfinite(r[y]) else ":") for y in YEARS]
        lines.append(f"A,V16110,{sec},{r['z']},{EU.get(r['c'], r['c'])}\t" + "\t".join(vals))
    open(os.path.join(a.out, "sbs_sc_ovw.tsv"), "w").write("\n".join(lines) + "\n")
    pr = []
    for c in C + ["EA"]:
        x = rng.uniform(0.8, 1.2) if c != "EA" else 0.9
        for m, v in (("EXCH", x), ("PPP_B1GQ", x * rng.uniform(0.6, 1.0)), ("PPP_P51G", x * rng.uniform(0.6, 1.1))):
            pr.append({"REF_AREA": ISO3.get(c, "EA19"), "MEASURE": m, "TIME_PERIOD": 2015, "OBS_VALUE": round(v, 4)})
    pd.DataFrame(pr).to_csv(os.path.join(a.out, "oecd_ppp.csv"), index=False)

    tpath = os.path.abspath(a.out).rstrip("/") + "-truth.json"
    json.dump({"link": truth, "effect": a.effect,
               "ai_firms": F.loc[F["kind"] == "ai", "bvd"].tolist(),
               "excluded_from_pool": F.loc[F["kind"].isin(["rob", "ai_pre2011"]), "bvd"].tolist(),
               "homonyms": F.loc[F["kind"] == "homonym", "bvd"].tolist()}, open(tpath, "w"))
    print(f"made-up inputs in {a.out}: {len(orb)} firms, {len(app)} applicant rows, {len(cls)} class rows")


if __name__ == "__main__":
    main()
