# Improvement report: AI patents and firm productivity in Europe (event study)

| | |
|---|---|
| Study | Productivity performance, distance to frontier and AI innovation: Firm-level evidence from Europe |
| Authors | Larissa da Silva Marioni, Ana Rincon-Aznar and Francesco Venturini, 2024 |
| Version used | Journal of Economic Behavior and Organization 228 (2024) 106762, https://doi.org/10.1016/j.jebo.2024.106762 (CC BY 4.0) |
| Census score before | 2 of 6: method described in detail, in the article and in an earlier report by one of its authors; no code or data published: the authors state that they do not have permission to share the data |
| Census score after | 3 of 6: code for every step from the firm and patent records to the estimate behind Figure 1, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Claude Opus, under the census project's improvement protocol |
| Cost | 8.12 dollars at API list prices: 4.88 for the searches, the code and its checks and 3.24 for the second check and this repository |

## 1. Summary
The authors published no code and may not share their data, which come from a commercial firm database (ORBIS Europe) and from OECD patent records (REGPAT). This repository adds code, written from the article and from the companion report it cites for data construction, that goes from those records to the pooled LP-DiD estimate behind Figure 1 and to the conversion into percent of footnote 15, with every choice the article leaves open as a named switch. The code was tested on made-up files only; it gives no number of the study, and a holder of the data can run it to check the published 0.567.

## 2. What the authors published
The article, with its method (Eqs. 2 and 3, Section 4.1, the notes to Figure 1 and Table A.8) and the lists of AI patent classes (Tables A.1 to A.4). Its data statement reads: "The authors do not have permission to share data." The companion report (Pompei and Venturini 2022, UNTANGLED deliverable D5.1, Zenodo record 6457973) describes the productivity index, the trimming, the weights and the name matching between patent applicants and firms; it holds no data or code.
Places searched by the census project on 23 December 2026: the publisher's page (refused the script; seen in the project lead's browser: data statement as above, no supplementary file noted), RePEc, the authors' pages, ORCID, the project's Zenodo community, GitHub, Zenodo, DataCite, Hugging Face, Mendeley Data (inconclusive), OSF, Harvard Dataverse and openICPSR (the last three refused or failed). Searched again on 29 December 2026: GitHub repositories (two queries) and DataCite: nothing.

## 3. What was improved
`code/chain.py` holds the chain, in the order of the article: AI patent classes read from the article's Tables A.1 to A.4 and robotics classes from the companion's Table A.1; applications classified; applicant names harmonised and linked to firms (exact match within country, then a 2-gram similarity with inverse-frequency weights above 0.75, then a check of postal code or city); treated firms (first AI application 2011 to 2019) and the control pool (no AI, robotics or additive manufacturing patent); the firm panel deflated by industry, converted at 2015 PPPs, with capital by perpetual inventory; the two trimming steps; the superlative productivity index relative to the industry-by-country mean; national and global frontiers and the distance to them; representativeness weights from Eurostat business statistics; propensity score matching by cohort (probit, ten nearest neighbours, common support); the LP-DiD regression of Dube et al. (2023), single-year and pooled; Table 1 statistics of the control group; and the footnote 15 conversion.
`code/settings.json` holds every switch and the column names of the inputs. `code/run_all.py` runs the whole chain. `test/` holds the generator of made-up files, the tests and the printed values used by the conversion test.

## 4. How it was checked
All by the census project, on made-up files written in the layout of the real ones (`test/make_fake.py`), and on hand-made cases. Results in `out/checks.txt`.
- Hand cases (perpetual inventory, productivity index, frontier, names, weighted median, class symbols): all pass.
- Made-up files with a set effect of 0.25 log points: the pooled post-treatment estimate is 0.269 (s.e. 0.012), within two standard errors; the pooled pre-treatment estimate is 0.000 (0.012).
- Made-up files with no effect: the six single-year estimates and the pooled pre-treatment estimate are within two standard errors of zero; the pooled post-treatment estimate, 0.021 (s.e. 0.010), is just outside the two-standard-error band set before the run. This check is reported as failed. Diagnostics run after it: with the base at the year before the event instead of the pre-treatment mean, the same files give 0.006 (0.011); in made-up files where AI firms are not more productive to begin with, 0.012 (0.010). A second check on twelve further no-effect worlds (other seeds of the same generator) found a small upward tendency of the estimate, about 0.009 on average against a standard error near 0.013 for a single run. It is about the same with the base at the year before the event (0.011), without higher productivity of AI firms (0.007) and without the distance-to-frontier control, and a separate implementation of the stated estimator, written by the second checker, gives the same average (0.009). So the 0.021 is this small tendency of the estimator, as the article states it, on these made-up files, plus chance; it is not a coding error and not an effect of the choice of base. Its source within the made-up files was not pinned down.
- The link: no false pair, every true pair with matching harmonised names found; 6 of 360 made-up names with one letter dropped fall below the 0.75 similarity cut.
- Five planted errors (controls that include treated firms' later years, a base at the event year, a link without country, a frontier from all firms, a labour share by year): each one makes at least one test fail.
- The class lists are read from the article's text (288 AI symbols) and from the companion's text (15 robotics symbols).
- The whole run repeated from a clean copy gives identical files.
- The made-up files use made-up class symbols only; the generator copies no symbol of the article's or the companion's tables.
- The conversion of footnote 15, on the values the article prints (`test/targets.tsv`): see section 6.

## 5. What it does not do
It gives no number of the study: it has never run on the authors' data, and made-up data never count. It does not reproduce the hand check of matched names, nor the geocoding of missing addresses that the companion describes (a paid service). The list of additive manufacturing classes is printed in neither document; without that list, such firms stay in the control pool. The distance-to-frontier regressions of Table 2 are not coded.

## 6. Choices the paper does not state
Each is a switch in `code/settings.json`, listed with its place in `out/choices.tsv`. The ones most likely to move the estimate: the base of the outcome (the text says the pre-treatment mean, Eq. 3 writes the year before the event: default the mean); which distance to the frontier is a control (default national); the frontier level (default the median of the top 5 percent, as in the companion); trimming of firm-years rather than whole firms, over the pooled sample; matching with replacement and the treatment of the 2011 cohort (no year before the event, not matched); the labels of event time (the article's Table A.8 prints zeros at event time 0; read here as the reference year, the year before the first AI application); no weights in the event study (the note to Figure 1 names none). The leads and lags of the AI indicator named in Eq. 3 are collinear with the event in this sample and drop out.
Footnote 15. The article converts the pooled estimate into percent as 100 x ln((G + 0.567) / G), with G the mean or median distance of the control group to the frontier (Table 1). With the printed values this gives 11.0 percent (mean, national frontier, 4.896), 6.2 percent (mean, global, 8.825) and 6.3 percent (median, global, 8.724), as printed. With the median distance to the national frontier, 7.122, it gives 7.7 percent; the text and the abstract print 17 percent. The value 17 percent follows if G is 3.067, the control group's median in the MFP row of Table 1. The worked example in footnote 15 prints 13 percent where its own two steps give 11 percent. Under the formula and the printed values, the four percentages range from 6.2 to 11 percent.

## 7. How to get the data
ORBIS Europe (the article uses the July 2021 vintage): a licence from Moody's Bureau van Dijk; not obtained. OECD REGPAT (January 2021 release): on request from the OECD; not obtained. Eurostat price indices by industry (nama_10_a64) and business statistics (sbs_sc_ovw), and OECD PPPs: public; not fetched, since they are of no use without the firm data. The repository holds no data; `inputs/README.txt` lists each file and its layout.

## 8. How to run it
Python 3.11 with numpy, pandas, scipy, statsmodels and scikit-learn.
`python3 code/run_all.py <inputs folder>` runs the chain and writes `out/`. Made-up files and tests: `python3 test/make_fake.py test/fake-a --effect 0.25 --seed 7`, `python3 test/make_fake.py test/fake-0 --effect 0 --seed 11`, then `python3 test/run_tests.py test/fake-a test/fake-0` (add `--article <text> --companion <text>` to test the class lists on the real texts).

## 9. Files
`original/`: nothing; the authors published no code or data. `improved/`: `code/` (the chain, the switches, the runner), `test/` (generator, tests, printed values for the conversion), `inputs/README.txt` and `inputs/SOURCES.tsv`, `out/` (the outputs of a run on made-up files and the checks).
