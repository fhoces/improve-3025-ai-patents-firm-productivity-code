## Improvement log (2026-12-29)

- Route 3 (data private: ORBIS Europe, commercial; REGPAT on request). Search for new materials (GitHub, DataCite): nothing.
- Built: Python code from the patent and firm records to the pooled LP-DiD estimate behind Figure 1 (target 0.567, s.e. 0.253, Obs. 5660, Table A.8) and the footnote 15 conversion; 40 switches with their place in the article or the companion report D5.1. Frozen note first (log/frozen.txt).
- Made-up files: effect 0.25 set in the generator, pooled post 0.269 (0.012), pass; no-effect world pooled post 0.021 (0.010), just outside 2 s.e., reported as failed (with pmd = 1: 0.006). Single-year and pre estimates pass. Link: no false pair; 6 of 360 one-letter variants below the 0.75 cut.
- Planted errors P1 to P5 all caught. Clean-copy rerun identical. Class lists read from the real texts: 288 AI, 15 robotics symbols.
- Footnote 15 on printed values: 11.0, 6.2, 6.3 match; median national gap 7.122 gives 7.7, printed 17; 17 follows from 3.067 (control median MFP, Table 1); footnote prints 13 where its steps give 11.
- Not covered: the hand check of matched names, geocoding (paid service), the additive manufacturing list (not printed), Table 2.
- Level proposed: 4, mark "our code, never run on the authors' data". Awaits the second check.

## Second check (2026-12-29)
- Checker's own code (from the article, the frozen note and the made-up files, before opening ours): pooled post 0.0133 (0.0106) with no effect, 0.2546 (0.0118) with effect 0.25; ours 0.0211 (0.0103) and 0.2691 (0.0122). Clean copy reproduces every output file.
- The 0.021: not a bug and not the choice of base. Over 12 more no-effect worlds both codes show a small upward tendency (about 0.009, single-run s.e. about 0.013), the same with base t-1, without selection, without the DTF control. Frozen test stays failed; report now says so.
- Base: "pre-treatment mean" is the article's word (p. 6); Eq. 3 writes t-1. Never-treated controls, ten matches, firm clusters, year dummies: the article's word. National DTF, frontier = median of the top 5 percent (companion's word), event-time shift 1, no weights, all four post years required: our readings, all in choices.tsv. Not switches: the matching year g-1 and the base t-1 of pre horizons.
- 7.7 against 17: recomputed (11.0, 7.7, 6.2, 6.3; 17.0 only with 3.067; footnote 15 prints 13 where its steps give 11.0). Report states it with no claim about intent.
- Planted by the checker: robotics firms left in the control pool, base mean ending at t-2, first "AI" year taken from any patent. All three caught; the base error only by 0.001 beyond the two-s.e. band (no hand case for the LP-DiD outcome).
- Fixed: the generator and two code examples typed seven symbols of the companion's Table A.1; now made-up symbols. Nothing moved (all outputs identical).
- Level 4 confirmed: steps stated, only the licensed inputs missing (precedents 1892, 3485).
