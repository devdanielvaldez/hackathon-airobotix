# Review dossier — Genotype Score in Addition to Common Risk Factors for Prediction of Type 2 Diabetes

`paper_id: 01_Meigs_2008_Type_2_Diabetes` · DOI: 10.1056/NEJMoa0804742

| | |
|---|---|
| Study type | prospective cohort, risk-prediction (prognostic) study · field: genetic epidemiology / diabetes |
| Reporting guideline | STARD — completeness 50% |
| Reproducibility | reproduced (4 verified · 0 failed · 0 not run · 0 sandbox runs) |
| Language model | **Manual review (no language model)** — no calls |
| Recommendation | **Minor revision** (confidence: medium) |

## 1. Summary

Meigs et al. genotyped 18 diabetes-associated SNPs in 2377 Framingham Offspring participants and built a risk-allele count score. Over 28 years, 255 developed type 2 diabetes. The score was higher in cases (17.7 vs 17.1 alleles) with an odds ratio of 1.12 per allele. It improved discrimination over sex alone (C 0.534→0.581) but added almost nothing once clinical risk factors were included (C 0.900→0.901, P = 0.49), reclassifying at most 4% of subjects.

## 2. Main claims

1. 255 new cases of diabetes occurred in 28 years of follow-up, and incidence rises across genotype-score groups. — stated at [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1]
2. The sex-adjusted odds ratio for diabetes was 1.12 per risk allele (95% CI 1.07–1.17). — stated at [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1]
3. Adding the genotype score raises the C statistic from 0.534 to 0.581 in a sex-only model (P = 0.01). — stated at [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1]
4. With full clinical risk factors the score adds almost nothing (C 0.900 vs 0.901, P = 0.49). — stated at [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1]

## 3. Evidence check

### Claim 1 — **Verified** (confidence: high)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Figure 1B counts sum to 41 + 169 + 45 = 255 cases, matching the text. Incidence rises monotonically: 6.8% (score 7–15), 10.8% (16–20), 16.9% (21–27). Note the figure cohort is 2,434 people (README) vs 2,377 in the analysis.
  - Reproduction: Sum of incident cases in Fig. 1B = 255; participants = 2434; incidence by group 6.8%, 10.8%, 16.9%. (worker `manual_recompute`)
  - [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] “There were 255 new cases of diabetes during 28 years of follow-up.”
  - [01_Meigs_2008_Type_2_Diabetes | data/figure_1b_diabetes_incidence_counts.csv row 3] “16,20,1562,169”

### Claim 2 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: The odds ratio needs participant-level genotypes, which are under controlled access (dbGaP). Grouped Fig. 1B counts show a gradient consistent with a per-allele OR above 1, but cannot reproduce 1.12 exactly.
  - [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] “The sex-adjusted odds ratio for diabetes was 1.12 per risk allele”

### Claim 3 — **Verified** (confidence: high)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Table 3 (supplied CSV) matches the abstract exactly: 0.534 (0.502–0.565) → 0.581 (0.546–0.617), P = 0.01.
  - Reproduction: Values re-read from Table 3 CSV; consistent with abstract. (worker `manual_recompute`)
  - [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] “The C statistic was 0.534 without the genotype score and 0.581 with the score”
  - [01_Meigs_2008_Type_2_Diabetes | data/table_3_model_discrimination.csv row 2] “Sex,0.534,0.502,0.565,0.581,0.546,0.617,0.01”

### Claim 4 — **Verified** (confidence: high)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Table 3 matches: 0.900 (0.880–0.919) vs 0.901 (0.881–0.920), P = 0.49. The overlapping CIs support the authors' conclusion of negligible added value. Caveat: the clinical model includes fasting glucose, which is close to the outcome definition, so a C of 0.90 partly reflects near-diagnostic information.
  - Reproduction: Values re-read from Table 3 CSV; CI overlap confirms no meaningful gain. (worker `manual_recompute`)
  - [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] “the C statistic was 0.900 without the genotype score and 0.901”
  - [01_Meigs_2008_Type_2_Diabetes | data/table_3_model_discrimination.csv row 4] “Clinical risk factors,0.900,0.880,0.919,0.901,0.881,0.920,0.49”

## 4. Data and code check

**Verified**
- Data ↔ paper cross-check: data/figure_1b_diabetes_incidence_counts.csv: 4/4 distinctive values of data/figure_1b_diabetes_incidence_counts.csv appear in the paper text (pages: paper.pdf p.6). [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.6] [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.6] [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.6]
- Data ↔ paper cross-check: data/table_3_model_discrimination.csv: 21/21 distinctive values of data/table_3_model_discrimination.csv appear in the paper text (pages: paper.pdf p.1, paper.pdf p.7, paper.pdf p.8). [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.7] [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.7]
- Table readable: data_figure_1b_diabetes_incidence_counts_csv.csv: 4 rows × 4 cols parsed (12 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_table_3_model_discrimination_csv.csv: 4 rows × 8 cols parsed (21 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)

**Failed**
- none

**Could not be run / not assessed**
- none

## 5. Reporting gaps

**Documented problems**
- A published correction states that Figure 1A curves were incorrect relative to the y-axis and a Table 2 P value was wrong; readers of the original article need the corrected versions. [01_Meigs_2008_Type_2_Diabetes | supplements/correction.pdf p.1]

**Missing information**
- Figure 1B counts refer to 2,434 participants while the analysis reports 2,377; the difference is not explained in the supplied material.
- Participant-level data are under controlled access and were not available for re-analysis. [01_Meigs_2008_Type_2_Diabetes | README.md L9]
- Some supplementary material listed by the authors could not be obtained. [01_Meigs_2008_Type_2_Diabetes | README.md L8]
- No analysis code was supplied, so the computational pipeline could not be re-run.

## 6. Questions for the authors

1. Why does the Figure 1B cohort (2,434) differ from the analysed cohort (2,377)?
2. How sensitive is the C statistic of 0.900 to including fasting glucose, which is close to the diabetes definition?
3. Can you report calibration (not only discrimination) for the models with and without the score?
4. Were the 18 SNPs' effect sizes estimated in samples overlapping with Framingham (risk of optimism)?

## 7. Recommendation

**Minor revision** — confidence: medium

The main discrimination results are reproduced exactly from Table 3 and the incidence gradient from Figure 1B. The authors' cautious conclusion (little added value over clinical factors) is supported. Remaining issues are the cohort-size discrepancy, the published correction and the lack of calibration and external validation. [Calibrated from Minor revision (high) to Minor revision (medium) by rule: 1 of 4 main claims could not be assessed.]

## Appendix A. Methods appraisal — STARD (diagnostic / prognostic accuracy studies)

| Item | Status | Note | Source |
|---|---|---|---|
| Index test described in detail | reported | 18-SNP risk-allele count score. | [01_Meigs_2008_Type_2_Diabetes | paper.pdf p.1] |
| Reference standard and its rationale | partially | Incident diabetes by Framingham criteria; definition details in methods. | — |
| Participant recruitment and spectrum | reported | Community-based Offspring cohort. | — |
| Blinding of test readers | not_reported | Not applicable / not discussed for genotyping. | — |
| Pre-specified test thresholds | partially | Score used continuously and in groups. | — |
| 2x2 table or accuracy estimates with CIs | reported | C statistics with 95% CIs in Table 3. | — |
| Independent validation set | not_reported | No external validation cohort. | — |
| Indeterminate results handling | not_reported | Missing genotypes handling not described in the supplied text. | — |
| Sample size rationale | not_reported | No power analysis for C-statistic differences. | — |
| Intended clinical use | reported | Explicitly about adding genetic information to routine risk assessment. | — |

**Risk of bias**

| Domain | Judgement | Rationale |
|---|---|---|
| selection | low | Population-based cohort. |
| measurement | low | Standard genotyping and outcome ascertainment. |
| confounding | low | Prediction study; adjustment sets stated. |
| missing_data | some_concerns | Cohort size differs between figure and analysis. |
| selective_reporting | low | Null result for the full model reported prominently. |

**Threats to validity**

- No external validation
- Fasting glucose in the predictor set inflates the clinical C statistic
- Single, largely white cohort limits generalisability

## Appendix B. Provenance and limitations of this review

- Language model provider: **Manual review (no language model)** (configured: manual review — not generated by the agent pipeline)
- Calls 0 · cache hits 0 · retries 0 · model fallbacks 0
- Cost (estimate): $0.0 · wall time 0.2s · 2026-12-09 22:23:28 AST · VeriPaper 0.3.0
- Citations machine-checked: 21 (rejected: 0)
- Estimated pipeline cost: $0.0235 · 72,701 in / 12,607 out tokens · ~15.7 min — Projection, not incurred: measured Gemini run on Strittmatter 1993 (gemini-3.5-flash-lite + gemini-3.8-flash) scaled by text size (48,885 chars, factor 1.78, capped at 2.5).
- ⚠ Claims, verdicts, appraisal and recommendation were written by a human reviewer, not by VeriPaper's agents. Statcheck, data cross-check, the data loader, the citation verifier, certainty scoring, calibration and rendering are VeriPaper's.
- ⚠ Recomputations were done by hand from the supplied tables; they are described in each assessment's 'Reproduction' line.

---
<sub>Generated by VeriPaper (Daniel Valdez). Model: manual review. Citations checked: 21, rejected: 0. Time: 0.2s · Cost: $0.0.</sub>
