Inputs for code/run_all.py. None of the real ones are here: the firm data are commercial and the authors may not
share theirs. Put these files in one folder and give that folder to run_all.py. Names and columns are set in
code/settings.json; change them there, not in the code.

orbis.csv                 ORBIS Europe export, one row per firm, wide by year 2011-2019 (BvD ID number, name, country
                          ISO code, city, postcode, NACE Rev. 2 core code, date of incorporation; per year: number of
                          employees, added value, fixed assets, depreciation and amortization, costs of employees,
                          thousand euro). The article uses the July 2021 vintage. Licence from Moody's Bureau van Dijk.
202101_EPO_App_reg.txt    OECD REGPAT, January 2021: applicants (application id, name, city, postal code, country).
202101_EPO_CPC.txt        OECD REGPAT, January 2021: CPC symbols by application, with priority and filing years.
202101_EPO_IPC.txt        optional, REGPAT IPC symbols (used for the robotics list only).
article.txt               text of the article (CC BY 4.0); the AI symbols are read from its Tables A.1 to A.4.
companion-d51.txt         text of Pompei and Venturini (2022), UNTANGLED D5.1 (Zenodo 6457973); robotics symbols are
                          read from its Table A.1.
am_cpc.txt                optional: additive manufacturing CPC symbols (Meniere et al. 2017, Figure 1), one per line.
nama_10_a64.tsv           Eurostat price indices by industry, 2015 = 100 (B1G and P51G), Eurostat TSV layout.
sbs_sc_ovw.tsv            Eurostat SBS persons employed by country, NACE division, size class and year (TSV layout).
oecd_ppp.csv              OECD PPPs for GDP and GFCF and exchange rates, 2015 (REF_AREA, MEASURE, TIME_PERIOD, OBS_VALUE).
rejected_pairs.tsv        optional: name pairs rejected by a manual check (app_name, id).

test/make_fake.py writes made-up files in these layouts.
