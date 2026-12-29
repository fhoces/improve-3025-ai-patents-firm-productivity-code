# Improvement of "Productivity performance, distance to frontier and AI innovation: Firm-level evidence from Europe" (da Silva Marioni, Rincon-Aznar and Venturini)

Journal of Economic Behavior and Organization 228 (2024) 106762, https://doi.org/10.1016/j.jebo.2024.106762

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the
article and an earlier report by one of its authors, that goes from firm accounts and patent records to the event-study estimate behind
Figure 1 (the productivity of firms after a first AI patent), with tests on made-up files. Everything is in `improved/`. It holds none of
the authors' materials and no data: the files in `improved/test/fake-0` and `improved/test/fake-a` are made up.

## Where to get the original materials

- **The article**: https://doi.org/10.1016/j.jebo.2024.106762 (open access). The authors state that they may not share the data.
- **The companion report** (Pompei and Venturini 2022, deliverable D5.1): https://zenodo.org/records/6457973
- **Firm accounts**: ORBIS Europe, sold by Moody's Bureau van Dijk.
- **Patent records**: OECD REGPAT, on request to the OECD.
- **Industry deflators and purchasing power parities**: Eurostat and OECD, public. `improved/inputs/SOURCES.tsv` names every input.

## Running

Python 3 with numpy, pandas and statsmodels. From `improved/`:

    python3 code/run_all.py test/fake-a --out ../out-made-up          # the chain on made-up files with an effect
    python3 test/run_tests.py test/fake-a test/fake-0 --out ../checks.txt
    python3 test/run_tests.py test/fake-a test/fake-0 --article <article text> --companion <companion text>   # also reads the patent class lists

`test/make_fake.py` rebuilds the made-up files. On real files: set their paths and column names in `code/settings.json`.
