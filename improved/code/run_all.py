"""Run the whole chain: python3 code/run_all.py <inputs folder> [--out <folder>] [--settings <file>]

Reads the inputs named in settings.json from the inputs folder and writes, in the output folder:
main.txt (the pooled and single-year LP-DiD estimates and the footnote 15 conversion), lpdid.tsv, table1.tsv,
conversion.tsv, sample.tsv, matching.tsv, choices.tsv. Stops with a message when an input is missing.
"""
import argparse, json, os, sys
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402

PLACES = {
    "ai_cpc_match": "A Tables A.1-A.4", "robot_code_match": "C Table A.1", "ai_year_field": "A p. 8",
    "treated_window": "A p. 8", "legal_forms_and_stopwords": "C App. A (examples only)",
    "fuzzy_threshold": "C App. A", "location_filter": "C App. A", "link_file": "C App. A",
    "rejected_pairs_file": "C App. A (manual check)", "am_list_file": "A p. 7-8 (list not printed)",
    "deflate_va_item": "A p. 8", "deflate_k_item": "A p. 8", "deflator_unit": "A p. 8", "ppp_year": "A p. 8",
    "capital": "A p. 8; C p. 16", "trim_input_pct": "A p. 8", "trim_mfp_pct": "A p. 8", "trim_group": "not stated",
    "trim_unit": "A p. 8 ('companies')", "trim_growth": "C fn 9", "frontier_pct": "A p. 8",
    "frontier_level": "C fn 9", "age_plus_one": "not stated", "psm_mfp_lag": "A p. 5", "psm_neighbours": "A p. 5",
    "psm_replacement": "not stated", "psm_seed": "not stated", "keep_unmatched_treated": "not stated",
    "label_shift": "A Table A.8", "post_horizons": "A Fig. 1", "pre_horizons": "A Table A.8",
    "pmd": "A p. 6 text vs Eq. 3", "control_group": "A p. 6", "dtf_control": "A Fig. 1 note (which gap not stated)",
    "treat_leads_lags": "A Eq. 3, Fig. 1 note", "lp_weights": "A Fig. 1 note (none named)",
    "pooled_require_all": "not stated", "sbs_size_classes": "C eq. 8, fn 10", "sbs_indicator": "C eq. 8",
    "stats_weight": "A Table 1 note; C eq. 8",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out"))
    ap.add_argument("--settings", default=os.path.join(HERE, "settings.json"))
    a = ap.parse_args()
    S = chain.load_settings(a.settings)
    os.makedirs(a.out, exist_ok=True)
    r = chain.run(a.inputs, S)
    lp = r["lp"].copy()
    lp["dropped"] = lp["dropped"].map(lambda x: ";".join(x))
    lp.to_csv(os.path.join(a.out, "lpdid.tsv"), sep="\t", index=False, float_format="%.6f")
    pd.DataFrame([{"group": "control", **r["table1_control"]}, {"group": "treated", **r["table1_treated"]}]).to_csv(
        os.path.join(a.out, "table1.tsv"), sep="\t", index=False, float_format="%.6f")
    r["conversion"].to_csv(os.path.join(a.out, "conversion.tsv"), sep="\t", index=False, float_format="%.6f")
    pd.Series(r["sample"]).to_csv(os.path.join(a.out, "sample.tsv"), sep="\t", header=False)
    r["match_log"].to_csv(os.path.join(a.out, "matching.tsv"), sep="\t", index=False)
    rows = [{"switch": k, "value": json.dumps(S[k]), "place": PLACES.get(k, "")} for k in S
            if k in PLACES]
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "choices.tsv"), sep="\t", index=False)
    pp = lp[lp["h"] == "pooled post"].iloc[0]
    pr = lp[lp["h"] == "pooled pre"].iloc[0]
    with open(os.path.join(a.out, "main.txt"), "w") as f:
        f.write(f"inputs: {os.path.basename(os.path.abspath(a.inputs))}\n")
        f.write(f"pooled post-treatment ATT: {pp['coef']:.6f} (s.e. {pp['se']:.6f}), obs {pp['n']}\n")
        f.write(f"pooled pre-treatment:      {pr['coef']:.6f} (s.e. {pr['se']:.6f}), obs {pr['n']}\n")
        for _, x in lp[lp["h"].map(lambda h: not isinstance(h, str))].iterrows():
            f.write(f"event time {x['event_time_paper']:+d}: {x['coef']:.6f} ({x['se']:.6f}), obs {x['n']}\n")
        f.write("regressors dropped as collinear in the LP-DiD sample: " + pp["dropped"] + "\n")
        for _, c in r["conversion"].iterrows():
            f.write(f"footnote 15 conversion with {c['gap']} = {c['G']:.4f}: {c['pct']:.2f} percent\n")
        f.write("sample: " + json.dumps(r["sample"]) + "\n")
    print(open(os.path.join(a.out, "main.txt")).read())


if __name__ == "__main__":
    main()
