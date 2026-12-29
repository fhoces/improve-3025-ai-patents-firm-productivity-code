"""Chain for the estimate behind Figure 1 of Marioni, Rincon-Aznar and Venturini (2024, JEBO 228, 106762).

Written by the census project from the article and from the companion report it cites for data construction
(Pompei and Venturini 2022, UNTANGLED D5.1). Never run on the authors' data. Every open choice is a switch in
settings.json; out/choices.tsv gives the place in the article (A) or the companion (C).

Steps: patent lists -> AI, robotics and AM applications -> applicant-to-firm link -> firm panel (deflated, PPP,
capital by perpetual inventory) -> trimming -> superlative MFP index -> frontiers and distance to frontier ->
representativeness weights -> propensity score matching by cohort -> LP-DiD (Dube et al. 2023), single-year and
pooled -> Table 1 style statistics of the control group -> footnote 15 conversion to percent.
"""
import json, os, re, sys, unicodedata
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
import numpy as np
import pandas as pd
import statsmodels.api as sm


class InputMissing(SystemExit):
    pass


def need(path, what):
    if not os.path.exists(path):
        raise InputMissing(f"STOP: input missing: {what} ({os.path.basename(path)}). See inputs/README.txt.")
    return path


def load_settings(path):
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------- 1. code lists, read from the texts at run time
CPC_RE = re.compile(r"^([A-HY]\d\d[A-Z])\s*0*(\d+)(?:/(\d+))?$")


def norm_code(s):
    """'H99Z   3/08' -> 'H99Z3/08'; 'Y98R009/16' -> 'Y98R9/16'; 'Y98S030' -> 'Y98S30' (made-up symbols)."""
    s = re.sub(r"\s+", "", str(s).strip().upper())
    m = CPC_RE.match(s)
    if not m:
        return None
    return m.group(1) + m.group(2) + ("/" + m.group(3) if m.group(3) is not None else "")


def ai_codes_from_article(path):
    """CPC symbols of Tables A.1 to A.4 of the article (one symbol per line in the text copy)."""
    lines = open(need(path, "article text"), encoding="utf-8", errors="replace").read().splitlines()
    codes, inside = [], False
    for ln in lines:
        t = ln.strip()
        if re.match(r"^Table A\.[1-4]( \(continued\)\.)?$", t):
            inside = True
            continue
        if re.match(r"^Table A\.([5-9]|\d\d)", t):
            inside = False
        if inside:
            c = norm_code(t) if "/" in t else None
            if c:
                codes.append(c)
    if not codes:
        raise SystemExit("STOP: no CPC symbol found in Tables A.1 to A.4 of the article text.")
    return sorted(set(codes))


def robot_codes_from_companion(path):
    """CPC and IPC symbols of Table A.1 of the companion report (robotics)."""
    txt = open(need(path, "companion report text"), encoding="utf-8", errors="replace").read()
    m = re.search(r"Table A\.1 List of CPC and IPC classes(.*?)The string matching approach", txt, re.S)
    if not m:
        raise SystemExit("STOP: Table A.1 of the companion report not found in its text.")
    out = [norm_code(t) for t in m.group(1).split()]
    out = sorted({c for c in out if c})
    if not out:
        raise SystemExit("STOP: no robotics symbol found in the companion's Table A.1.")
    return out


def match_codes(series, codes, how):
    codes = list(codes)
    if how == "exact":
        return series.isin(set(codes))
    if how == "prefix":
        pat = "^(" + "|".join(re.escape(c) for c in codes) + ")"
        return series.str.match(pat, na=False)
    raise ValueError(how)


# ---------------------------------------------------------------- 2. patents
def read_patents(inp, S):
    a, c = S["regpat_app"], S["regpat_cpc"]
    app = pd.read_csv(need(os.path.join(inp, a["file"]), "REGPAT applicants"), sep=a["sep"], dtype=str)
    app = app.rename(columns={a["appln_id"]: "appln_id", a["name"]: "app_name", a["city"]: "app_city",
                              a["postcode"]: "app_postcode", a["country"]: "app_country"})
    cls = pd.read_csv(need(os.path.join(inp, c["file"]), "REGPAT CPC classes"), sep=c["sep"], dtype=str)
    cls = cls.rename(columns={c["appln_id"]: "appln_id", c["prio_year"]: "prio_year", c["app_year"]: "app_year",
                              c["code"]: "code"})
    cls["code"] = cls["code"].map(norm_code)
    ipc_s = S.get("regpat_ipc")
    if ipc_s and os.path.exists(os.path.join(inp, ipc_s["file"])):
        ipc = pd.read_csv(os.path.join(inp, ipc_s["file"]), sep=ipc_s["sep"], dtype=str)
        ipc = ipc.rename(columns={ipc_s["appln_id"]: "appln_id", ipc_s["code"]: "ipc"})
        ipc["ipc"] = ipc["ipc"].map(norm_code)
    else:
        ipc = pd.DataFrame(columns=["appln_id", "ipc"])
    return app, cls, ipc


def classify_applications(inp, S, cls, ipc):
    ai = ai_codes_from_article(os.path.join(inp, S["article_text"]))
    rob = robot_codes_from_companion(os.path.join(inp, S["companion_text"]))
    amf = os.path.join(inp, S["am_list_file"]) if S.get("am_list_file") else None
    am = []
    if amf and os.path.exists(amf):
        am = sorted({norm_code(x) for x in open(amf).read().split() if norm_code(x)})
    cls = cls.copy()
    cls["is_ai"] = match_codes(cls["code"], ai, S["ai_cpc_match"])
    cls["is_rob"] = match_codes(cls["code"], rob, S["robot_code_match"])
    cls["is_am"] = match_codes(cls["code"], am, "exact") if am else False
    yr = S["ai_year_field"]
    per = cls.groupby("appln_id").agg(is_ai=("is_ai", "max"), is_rob=("is_rob", "max"), is_am=("is_am", "max"),
                                      year=(yr, "first"))
    if len(ipc):
        rob_ipc = ipc.loc[match_codes(ipc["ipc"], rob, S["robot_code_match"]), "appln_id"].unique()
        per.loc[per.index.isin(rob_ipc), "is_rob"] = True
    per["year"] = pd.to_numeric(per["year"], errors="coerce")
    info = {"ai_codes": len(ai), "robot_codes": len(rob), "am_codes": len(am)}
    return per.reset_index(), info


# ---------------------------------------------------------------- 3. names and the link
def harmonise(name, drop):
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    toks = [t for t in s.split() if t not in drop]
    return " ".join(toks)


def _pc(x):
    return re.sub(r"[^A-Z0-9]", "", str(x).upper()) if isinstance(x, str) else ""


def link_applicants(app, firms, S, inp, name_only=False):
    """Applicant names to ORBIS firms (companion, Appendix A). Returns columns app_name, app_country, id, how."""
    if S.get("link_file"):
        lk = pd.read_csv(need(os.path.join(inp, S["link_file"]), "link file"), sep="\t", dtype=str)
        return lk
    from sklearn.feature_extraction.text import TfidfVectorizer
    drop = set(S["legal_forms_and_stopwords"])
    A = app.drop_duplicates(["app_name", "app_country"])[["app_name", "app_country", "app_city", "app_postcode"]].copy()
    A["h"] = A["app_name"].map(lambda x: harmonise(x, drop))
    F = firms[["id", "name", "country", "city", "postcode"]].drop_duplicates("id").copy()
    F["h"] = F["name"].map(lambda x: harmonise(x, drop))
    keys = ["h"] if name_only else ["h", "app_country"]
    ex = A.merge(F.rename(columns={"country": "app_country"}) if not name_only else F, on=keys, how="inner")
    ex["how"], ex["score"] = "exact", 1.0
    done = set(zip(ex["app_name"], ex["app_country"]))
    rest = A[[(n, c) not in done for n, c in zip(A["app_name"], A["app_country"])]]
    fz = []
    if len(rest):
        vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 2), lowercase=False)
        vec.fit(pd.concat([F["h"], rest["h"]]).replace("", " "))
        for ctry, grp in rest.groupby("app_country"):
            pool = F if name_only else F[F["country"] == ctry]
            if not len(pool):
                continue
            sim = (vec.transform(grp["h"].replace("", " ")) @ vec.transform(pool["h"].replace("", " ")).T).toarray()
            best = sim.argmax(axis=1)
            for k, (_, r) in enumerate(grp.iterrows()):
                s = sim[k, best[k]]
                if s >= S["fuzzy_threshold"]:
                    f = pool.iloc[best[k]]
                    fz.append({**r.to_dict(), "id": f["id"], "name": f["name"], "city": f["city"],
                               "postcode": f["postcode"], "how": "2-gram", "score": float(s)})
    L = pd.concat([ex, pd.DataFrame(fz)], ignore_index=True) if fz else ex
    if S["location_filter"] and len(L):
        a_pc, f_pc = L["app_postcode"].map(_pc), L["postcode"].map(_pc)
        a_ci, f_ci = L["app_city"].map(_pc), L["city"].map(_pc)
        both_pc = (a_pc != "") & (f_pc != "")
        both_ci = (a_ci != "") & (f_ci != "")
        ok = (both_pc & (a_pc == f_pc)) | (both_ci & (a_ci == f_ci)) | (~both_pc & ~both_ci)
        L = L[ok]
    rp = os.path.join(inp, S["rejected_pairs_file"]) if S.get("rejected_pairs_file") else None
    if rp and os.path.exists(rp):
        rej = pd.read_csv(rp, sep="\t", dtype=str)
        bad = set(zip(rej["app_name"], rej["id"]))
        L = L[[(n, i) not in bad for n, i in zip(L["app_name"], L["id"])]]
    return L[["app_name", "app_country", "id", "how", "score"]].reset_index(drop=True)


def firm_patent_status(app, per, link, S):
    x = app[["appln_id", "app_name", "app_country"]].merge(link[["app_name", "app_country", "id"]],
                                                            on=["app_name", "app_country"])
    x = x.merge(per, on="appln_id")
    g = x.groupby("id")
    st = pd.DataFrame({"ever_ai": g["is_ai"].max(), "ever_rob": g["is_rob"].max(), "ever_am": g["is_am"].max()})
    first = x[x["is_ai"]].groupby("id")["year"].min()
    st["first_ai"] = first
    lo, hi = S["treated_window"]
    st["treated"] = st["first_ai"].between(lo, hi)
    return st.reset_index()


# ---------------------------------------------------------------- 4. firm panel
def read_orbis(inp, S):
    o = S["orbis"]
    raw = pd.read_csv(need(os.path.join(inp, o["file"]), "ORBIS export"), sep=o["sep"], dtype=str,
                      keep_default_na=False)
    y0, y1 = S["years"]
    rows = []
    base = raw[[o["id"], o["name"], o["country"], o["city"], o["postcode"], o["nace"], o["incorporation"]]].copy()
    base.columns = ["id", "name", "country", "city", "postcode", "nace", "inc"]
    for y in range(y0, y1 + 1):
        d = base[["id"]].copy()
        d["year"] = y
        for k, pat in o["per_year"].items():
            col = pat.format(y=y)
            if col not in raw.columns:
                raise InputMissing(f"STOP: ORBIS column missing: {col}")
            v = raw[col].where(~raw[col].isin(o["na"]))
            d[k] = pd.to_numeric(v.str.replace(",", "", regex=False), errors="coerce")
        rows.append(d)
    p = pd.concat(rows, ignore_index=True)
    base["nace2"] = pd.to_numeric(base["nace"].str[:2], errors="coerce")
    base["inc_year"] = pd.to_numeric(base["inc"].str[-4:], errors="coerce")
    p = p.merge(base[["id", "country", "nace2", "inc_year"]], on="id")
    return base, p


def eurostat_tsv(path):
    t = pd.read_csv(path, sep="\t", dtype=str)
    key = t.columns[0]
    dims = key.split("\\")[0].split(",")
    t[dims] = t[key].str.split(",", expand=True)
    t = t.drop(columns=key)
    t = t.melt(id_vars=dims, var_name="year", value_name="v")
    t["year"] = pd.to_numeric(t["year"].str.strip(), errors="coerce")
    t["v"] = pd.to_numeric(t["v"].str.strip().str.split(" ").str[0], errors="coerce")
    return t


def nace_divisions(code):
    """Eurostat aggregate code -> set of NACE 2-digit divisions: 'C10-C12' -> 10..12, 'J62_J63' -> {62, 63}."""
    out = set()
    for part in code.split("_"):
        m = re.match(r"^[A-U](\d\d)(?:-[A-U](\d\d))?$", part)
        if m:
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
            out.update(range(a, b + 1))
    return out


def deflate(p, inp, S):
    d = eurostat_tsv(need(os.path.join(inp, S["deflators_file"]), "Eurostat price indices"))
    d = d[d["unit"] == S["deflator_unit"]]
    m = []
    for code in d["nace_r2"].unique():
        for n2 in nace_divisions(code):
            m.append((code, n2, len(nace_divisions(code))))
    m = pd.DataFrame(m, columns=["nace_r2", "nace2", "width"]).sort_values("width").drop_duplicates("nace2")
    d = d.merge(m[["nace_r2", "nace2"]], on="nace_r2")
    va = d[d["na_item"] == S["deflate_va_item"]][["geo", "nace2", "year", "v"]].rename(columns={"v": "p_va", "geo": "country"})
    kk = d[d["na_item"] == S["deflate_k_item"]][["geo", "nace2", "year", "v"]].rename(columns={"v": "p_k", "geo": "country"})
    eu = S.get("eurostat_country_codes", {})
    q = p.assign(c_eu=p["country"].replace(eu))
    va, kk = va.rename(columns={"country": "c_eu"}), kk.rename(columns={"country": "c_eu"})
    q = q.merge(va, on=["c_eu", "nace2", "year"], how="left").merge(kk, on=["c_eu", "nace2", "year"], how="left")
    ppp = pd.read_csv(need(os.path.join(inp, S["ppp_file"]), "OECD PPP"), dtype={"REF_AREA": str})
    ppp = ppp[ppp["TIME_PERIOD"] == S["ppp_year"]].pivot_table(index="REF_AREA", columns="MEASURE", values="OBS_VALUE")
    iso3 = S.get("oecd_area_codes", {})
    ea = ppp.loc[iso3.get("EA", "EA"), "EXCH"]
    ppp = ppp.rename(index={v: k for k, v in iso3.items()})
    fac_va = (ppp["EXCH"] / ea) / ppp["PPP_B1GQ"]   # euro -> national currency -> PPP dollars
    fac_k = (ppp["EXCH"] / ea) / ppp["PPP_P51G"]
    q["Y"] = q["va"] / (q["p_va"] / 100) * q["country"].map(fac_va)
    q["FA"] = q["fa"] / (q["p_k"] / 100) * q["country"].map(fac_k)
    q["DEP"] = q["dep"] / (q["p_k"] / 100) * q["country"].map(fac_k)
    q["share_y"] = q["wages"] / q["va"]          # nominal labour share
    return q


def capital(q, S):
    q = q.sort_values(["id", "year"]).copy()
    if S["capital"] == "fa":
        q["K"] = q["FA"]
        return q
    K = np.full(len(q), np.nan)
    ids, yrs, fa, dep = q["id"].values, q["year"].values, q["FA"].values, q["DEP"].values
    for i in range(len(q)):
        new = i == 0 or ids[i] != ids[i - 1] or yrs[i] != yrs[i - 1] + 1 or not np.isfinite(K[i - 1])
        if new or not (np.isfinite(fa[i - 1]) and fa[i - 1] > 0):
            K[i] = fa[i]
            continue
        delta = dep[i] / fa[i - 1] if np.isfinite(dep[i]) else np.nan
        inv = fa[i] - fa[i - 1] + (dep[i] if np.isfinite(dep[i]) else 0.0)
        K[i] = (1 - delta) * K[i - 1] + inv if np.isfinite(delta) else fa[i]
    q["K"] = K
    return q


def _pct_mask(x, lo, hi, groups=None):
    if groups is None:
        a, b = np.nanpercentile(x, [lo, hi])
        return (x >= a) & (x <= b)
    lo_s = x.groupby(groups).transform(lambda s: np.nanpercentile(s, lo))
    hi_s = x.groupby(groups).transform(lambda s: np.nanpercentile(s, hi))
    return (x >= lo_s) & (x <= hi_s)


def _apply_trim(q, keep, S):
    if S["trim_unit"] == "firm":
        bad = set(q.loc[~keep, "id"])
        return q[~q["id"].isin(bad)]
    return q[keep]


def trim_inputs(q, S):
    q = q[(q["Y"] > 0) & (q["K"] > 0) & (q["emp"] > 0) & q["share_y"].notna()].copy()
    for v, src in (("lnY", "Y"), ("lnK", "K"), ("lnL", "emp")):
        q[v] = np.log(q[src])
    g = None if S["trim_group"] == "pooled" else [q["nace2"], q["year"]]
    lo, hi = S["trim_input_pct"]
    keep = _pct_mask(q["lnY"], lo, hi, g) & _pct_mask(q["lnK"], lo, hi, g) & _pct_mask(q["lnL"], lo, hi, g)
    return _apply_trim(q, keep, S)


def mfp_index(q, share_by="firm"):
    """Superlative index, companion eq. 6. share_by='firm': firm share averaged over its years."""
    q = q.copy()
    if share_by == "firm":
        q["s_i"] = q.groupby("id")["share_y"].transform("mean")
    else:
        q["s_i"] = q["share_y"]
    firm_s = q.drop_duplicates("id")[["id", "country", "nace2", "s_i"]]
    s_sc = firm_s.groupby(["country", "nace2"])["s_i"].mean().rename("s_sc")
    q = q.merge(s_sc, on=["country", "nace2"])
    for v in ("lnY", "lnK", "lnL"):
        q["m_" + v] = q.groupby(["country", "nace2"])[v].transform("mean")
    st = 0.5 * (q["s_i"] + q["s_sc"])
    q["lnA"] = (q["lnY"] - q["m_lnY"]) - (1 - st) * (q["lnK"] - q["m_lnK"]) - st * (q["lnL"] - q["m_lnL"])
    return q


def trim_mfp(q, S):
    lo, hi = S["trim_mfp_pct"]
    keep = _pct_mask(q["lnA"], lo, hi)
    if S["trim_growth"]:
        g = q.sort_values(["id", "year"]).groupby("id")["lnA"].diff()
        keep &= _pct_mask(g, lo, hi) | g.isna()
    return _apply_trim(q, keep, S)


def frontiers(q, S, by_all=False):
    p = S["frontier_pct"]

    def lev(s):
        if by_all:
            return s.median()
        cut = np.percentile(s, p)
        top = s[s >= cut]
        return {"median_top": top.median(), "mean_top": top.mean(), "threshold": cut}[S["frontier_level"]]
    fg = q.groupby(["nace2", "year"])["lnA"].apply(lev).rename("front_g")
    fn = q.groupby(["country", "nace2", "year"])["lnA"].apply(lev).rename("front_n")
    q = q.merge(fg, on=["nace2", "year"]).merge(fn, on=["country", "nace2", "year"])
    q["dtf_g"] = q["front_g"] - q["lnA"]
    q["dtf_n"] = q["front_n"] - q["lnA"]
    return q


def sbs_weights(q, inp, S):
    t = eurostat_tsv(need(os.path.join(inp, S["sbs_file"]), "Eurostat SBS employment"))
    t = t[t["indic_sb"] == S["sbs_indicator"]]
    t["nace2"] = t["nace_r2"].map(lambda c: min(nace_divisions(c)) if len(nace_divisions(c)) == 1 else np.nan)
    t = t.dropna(subset=["nace2"]).rename(columns={"geo": "country", "v": "emp_sbs"})
    cls = S["sbs_size_classes"]

    def sc(e):
        for lo, hi, lab in cls:
            if lo <= e <= hi:
                return lab
        return None
    q = q.copy()
    q["size_emp"] = q["emp"].map(sc)
    q["emp_orbis_cell"] = q.groupby(["country", "nace2", "size_emp", "year"])["emp"].transform("sum")
    t["country"] = t["country"].replace({v: k for k, v in S.get("eurostat_country_codes", {}).items()})
    q = q.merge(t[["country", "nace2", "size_emp", "year", "emp_sbs"]], on=["country", "nace2", "size_emp", "year"],
                how="left")
    q["w"] = q["emp_sbs"] / q["emp_orbis_cell"]
    return q


def build_panel(inp, S, share_by="firm", frontier_by_all=False):
    base, p = read_orbis(inp, S)
    q = capital(deflate(p, inp, S), S)
    n0 = len(q)
    q = trim_inputs(q, S)
    n1 = len(q)
    q = mfp_index(q, share_by)
    q = trim_mfp(q, S)
    n2 = len(q)
    q = frontiers(q, S, frontier_by_all)
    q = sbs_weights(q, inp, S)
    age = q["year"] - q["inc_year"] + (1 if S["age_plus_one"] else 0)
    q["ln_age"] = np.log(age.where(age > 0))
    q["ln_emp"] = np.log(q["emp"])
    counts = {"firm_years_read": n0, "after_input_trim": n1, "after_mfp_trim": n2, "firms": q["id"].nunique()}
    return base, q.sort_values(["id", "year"]).reset_index(drop=True), counts


# ---------------------------------------------------------------- 5. matching
def psm(q, status, S):
    rng = np.random.default_rng(S["psm_seed"])
    st = status.set_index("id")
    tr = st[st["treated"]]
    ever_any = set(st.index[st["ever_ai"] | st["ever_rob"] | st["ever_am"]])
    pool_ids = set(q["id"]) - ever_any
    lag = S["psm_mfp_lag"]
    q = q.copy()
    if lag in (1, 2):
        q["lnA_m"] = q.groupby("id")["lnA"].shift(lag).where(q.groupby("id")["year"].shift(lag) == q["year"] - lag)
    else:
        q["lnA_m"] = q["lnA"]
    xs = ["ln_age", "ln_emp"] + ([] if lag == "none" else ["lnA_m"])
    matches, log = [], []
    for g in sorted(tr["first_ai"].dropna().unique()):
        g = int(g)
        ids_g = set(tr.index[tr["first_ai"] == g])
        cs = q[(q["year"] == g - 1) & (q["id"].isin(ids_g | pool_ids))].dropna(subset=xs).copy()
        cs["d"] = cs["id"].isin(ids_g).astype(int)
        if cs["d"].sum() == 0:
            log.append((g, 0, 0, 0)); continue
        for dim in ("country", "nace2"):            # cells without a treated firm predict failure perfectly
            has = cs.groupby(dim)["d"].transform("max")
            cs = cs[has == 1]
        X = pd.concat([cs[xs], pd.get_dummies(cs["country"], prefix="c", drop_first=True, dtype=float),
                       pd.get_dummies(cs["nace2"].astype(int), prefix="s", drop_first=True, dtype=float)], axis=1)
        X = sm.add_constant(X.astype(float), has_constant="add")
        X = X.loc[:, X.std() > 0].assign(const=1.0) if X.shape[1] > 1 else X
        try:
            fit = sm.Probit(cs["d"].values, X.values).fit(disp=0, maxiter=200)
            ps = fit.predict(X.values)
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"STOP: probit failed for cohort {g}: {e}")
        cs["ps"] = ps
        T, C = cs[cs["d"] == 1], cs[cs["d"] == 0]
        if not len(C):
            continue
        lo, hi = C["ps"].min(), C["ps"].max()
        T = T[(T["ps"] >= lo) & (T["ps"] <= hi)]
        order = rng.permutation(len(C))
        cps, cid = C["ps"].values[order], C["id"].values[order]
        used = set()
        for _, r in T.iterrows():
            dist = np.abs(cps - r["ps"])
            if not S["psm_replacement"]:
                dist = np.where(np.isin(cid, list(used)), np.inf, dist)
            k = np.argsort(dist, kind="stable")[: S["psm_neighbours"]]
            k = k[np.isfinite(dist[k])]
            for j in k:
                matches.append((r["id"], cid[j], g))
                used.add(cid[j])
        log.append((g, int(cs["d"].sum()), len(T), len(C)))
    M = pd.DataFrame(matches, columns=["treated_id", "control_id", "cohort"])
    return M, pd.DataFrame(log, columns=["cohort", "treated_in_probit", "treated_on_support", "pool"])


# ---------------------------------------------------------------- 6. LP-DiD
def _drop_collinear(X, keep_first):
    cols, kept, dropped = list(X.columns), [], []
    M = np.empty((len(X), 0))
    for c in cols:
        v = X[c].values.astype(float)[:, None]
        T = np.hstack([M, v])
        if np.linalg.matrix_rank(T, tol=1e-9 * max(1, np.abs(T).max())) > M.shape[1]:
            M = T; kept.append(c)
        else:
            if c == keep_first:
                raise SystemExit("STOP: the event indicator is collinear with the fixed terms.")
            dropped.append(c)
    return X[kept], dropped


def lp_frame(q, firms, status, S):
    d = q[q["id"].isin(firms)][["id", "year", "lnA", "ln_age", "ln_emp", "dtf_n", "dtf_g", "w", "emp"]].copy()
    y0, y1 = S["years"]
    full = pd.MultiIndex.from_product([sorted(d["id"].unique()), range(y0, y1 + 1)], names=["id", "year"])
    d = d.set_index(["id", "year"]).reindex(full).reset_index()
    fa = status.set_index("id")["first_ai"]
    d["g"] = d["id"].map(fa.where(status.set_index("id")["treated"]))
    d["AI"] = ((d["g"].notna()) & (d["year"] >= d["g"])).astype(float)
    d["dAI"] = ((d["g"].notna()) & (d["year"] == d["g"])).astype(float)
    d = d.sort_values(["id", "year"]).reset_index(drop=True)
    gb = d.groupby("id")
    for k in range(-4, 5):
        d[f"y{k:+d}"] = gb["lnA"].shift(-k)
    for v in ("ln_age", "ln_emp", "dtf_n", "dtf_g"):
        d["L_" + v] = gb[v].shift(1)
    d["AI_m1"], d["AI_p1"] = gb["AI"].shift(1), gb["AI"].shift(-1)
    # pre-treatment mean of ln MFP over all observed years before t
    cs = gb["lnA"].transform(lambda s: s.shift(1).expanding().mean())
    d["pmd_max"] = cs
    return d


def lp_sample(d, S, plant=None):
    never = d["g"].isna()
    newly = d["dAI"] == 1
    if S["control_group"] == "never":
        ctrl = never
    else:  # not yet treated as well
        ctrl = never | (d["year"] + max(S["post_horizons"]) < d["g"])
    if plant == "P1":                       # planted error: treated firms' later years used as controls
        ctrl = ctrl | ((~never) & (d["year"] > d["g"]))
    return d[newly | ctrl].copy()


def lp_regress(s, yvar, S, ctrl_cols):
    s = s.dropna(subset=[yvar] + ctrl_cols)
    X = pd.concat([s[["dAI"] + ctrl_cols],
                   pd.get_dummies(s["year"].astype(int), prefix="yr", drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X.astype(float), has_constant="add")
    X, dropped = _drop_collinear(X, "dAI")
    if S["lp_weights"] == "employment":
        mod = sm.WLS(s[yvar].values, X, weights=(s["w"] * s["emp"]).values)
    else:
        mod = sm.OLS(s[yvar].values, X)
    fit = mod.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s["id"])[0]})
    return {"coef": fit.params["dAI"], "se": fit.bse["dAI"], "n": int(len(s)), "dropped": dropped,
            "n_treated": int(s["dAI"].sum())}


def lpdid(d, S, plant=None):
    s = lp_sample(d, S, plant)
    dtf = "L_dtf_n" if S["dtf_control"] == "national" else "L_dtf_g"
    ctrl = ["L_ln_age", "L_ln_emp", dtf] + (["AI_m1", "AI", "AI_p1"] if S["treat_leads_lags"] else [])
    if S["treat_leads_lags"]:
        s["AI_m1"] = s["AI_m1"].fillna(0); s["AI_p1"] = s["AI_p1"].fillna(s["AI"])
    base = s["pmd_max"] if S["pmd"] == "max" else s["y-1"]
    if plant == "P2":                       # planted error: base at t, not before t
        base = s["y+0"]
    out = []
    for h in S["pre_horizons"]:
        s["_y"] = s[f"y{h:+d}"] - s["y-1"]
        r = lp_regress(s, "_y", S, ctrl); r["h"] = h; out.append(r)
    for h in S["post_horizons"]:
        s["_y"] = s[f"y{h:+d}"] - base
        r = lp_regress(s, "_y", S, ctrl); r["h"] = h; out.append(r)
    post = s[[f"y{h:+d}" for h in S["post_horizons"]]]
    pre = s[[f"y{h:+d}" for h in S["pre_horizons"]]]
    req = S["pooled_require_all"]
    s["_post"] = (post.mean(axis=1, skipna=not req)) - base
    s["_pre"] = pre.mean(axis=1, skipna=not req) - s["y-1"]
    rp = lp_regress(s, "_post", S, ctrl); rp["h"] = "pooled post"
    rq = lp_regress(s, "_pre", S, ctrl); rq["h"] = "pooled pre"
    res = pd.DataFrame(out + [rq, rp])
    res["event_time_paper"] = [h + S["label_shift"] if isinstance(h, (int, np.integer)) else h for h in res["h"]]
    return res


# ---------------------------------------------------------------- 7. Table 1 statistics and footnote 15
def wmedian(x, w):
    o = np.argsort(x); x, w = np.asarray(x)[o], np.asarray(w)[o]
    c = np.cumsum(w)
    return x[np.searchsorted(c, 0.5 * c[-1])]


def table1(q, ids, S):
    d = q[q["id"].isin(ids)].dropna(subset=["dtf_n", "dtf_g", "lnA"])
    w = d["w"] if S["stats_weight"] == "w" else d["w"] * d["emp"]
    ok = w.notna() & (w > 0)
    d, w = d[ok], w[ok]
    out = {}
    for v in ("lnA", "dtf_n", "dtf_g"):
        out[v + "_mean"] = float(np.average(d[v], weights=w))
        out[v + "_median"] = float(wmedian(d[v].values, w.values))
    out["firm_years"] = int(len(d))
    return out


def convert(delta, gap):
    """Footnote 15: percent change = 100 x ln((gap + delta) / gap)."""
    return 100 * np.log((gap + delta) / gap)


# ---------------------------------------------------------------- 8. the whole chain
def run(inp, S, plant=None):
    app, cls, ipc = read_patents(inp, S)
    per, info = classify_applications(inp, S, cls, ipc)
    share_by = "year" if plant == "P5" else "firm"
    base, q, counts = build_panel(inp, S, share_by=share_by, frontier_by_all=(plant == "P4"))
    link = link_applicants(app, base, S, inp, name_only=(plant == "P3"))
    status = firm_patent_status(app, per, link, S)
    status = status[status["id"].isin(set(q["id"]))]
    M, mlog = psm(q, status, S)
    tr_ids = set(M["treated_id"])
    if S["keep_unmatched_treated"]:
        tr_ids |= set(status.loc[status["treated"], "id"])
    ctrl_ids = set(M["control_id"])
    firms = tr_ids | ctrl_ids
    st_all = status.set_index("id")
    st_full = pd.DataFrame({"id": sorted(firms)})
    st_full["treated"] = st_full["id"].isin(tr_ids)
    st_full["first_ai"] = st_full["id"].map(st_all["first_ai"]).where(st_full["treated"])
    d = lp_frame(q, firms, st_full, S)
    res = lpdid(d, S, plant)
    t1 = table1(q, ctrl_ids, S)
    t1_tr = table1(q, tr_ids, S)
    delta = float(res.loc[res["h"] == "pooled post", "coef"].iloc[0])
    conv = pd.DataFrame([{"gap": k, "G": t1[k], "pct": convert(delta, t1[k])}
                         for k in ("dtf_n_mean", "dtf_n_median", "dtf_g_mean", "dtf_g_median")])
    sample = {**counts, **info, "linked_applicants": int(len(link)), "treated_linked": int(status["treated"].sum()),
              "treated_matched": len(tr_ids), "controls_matched": len(ctrl_ids)}
    return {"lp": res, "table1_control": t1, "table1_treated": t1_tr, "conversion": conv, "sample": sample,
            "match_log": mlog, "link": link, "status": status, "panel": q, "lpframe": d}
