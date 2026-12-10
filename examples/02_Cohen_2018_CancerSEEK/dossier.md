# Review dossier — Detection and localization of surgically resectable cancers with a multi-analyte blood test

`paper_id: 02_Cohen_2018_CancerSEEK` · DOI: 10.1126/science.aar3247

| | |
|---|---|
| Study type | diagnostic accuracy (case-control) study · field: cancer diagnostics / liquid biopsy |
| Reporting guideline | STARD — completeness 55% |
| Reproducibility | partially reproduced (11 verified · 0 failed · 4 not run · 0 sandbox runs) |
| Language model | **Manual review (no language model)** — no calls |
| Recommendation | **Major revision** (confidence: medium) |

## 1. Summary

Cohen et al. describe CancerSEEK, which combines cell-free DNA mutations in 16 genes with 8 protein biomarkers, and apply it to 1005 patients with non-metastatic cancers of eight types and 812 healthy controls. They report a median sensitivity of 70% across cancer types (69–98% for five types without screening tests), specificity above 99% (7 of 812 controls positive), and tissue-of-origin localisation in a median of 83% of patients.

## 2. Main claims

1. Specificity is >99%: only 7 of 812 healthy controls scored positive. — stated at [02_Cohen_2018_CancerSEEK | paper.pdf p.1]
2. Median sensitivity across the eight cancer types is 70%, ranging from 98% (ovary) to 33% (breast). — stated at [02_Cohen_2018_CancerSEEK | paper.pdf p.3]
3. Sensitivities range from 69% to 98% for the five cancer types that have no screening test for average-risk people. — stated at [02_Cohen_2018_CancerSEEK | paper.pdf p.1]
4. CancerSEEK localised the cancer to a small number of anatomic sites in a median of 83% of patients. — stated at [02_Cohen_2018_CancerSEEK | paper.pdf p.1]

## 3. Evidence check

### Claim 1 — **Verified** (confidence: high)

*Certainty of evidence: **moderate** — independently recomputed in a sandbox worker; only 1 verified citation(s).*

- *manual_review* → Verified: Recomputed from Table S5: 7 positives among 812 'Normal' samples = 0.86% false-positive rate, specificity 99.1%.
  - Reproduction: Table S5 CancerSEEK Test Result, Normal: 7/812 positive → specificity 99.14%. (worker `manual_recompute`)
  - [02_Cohen_2018_CancerSEEK | paper.pdf p.1] “only 7 of 812 healthy controls scored positive”

### Claim 2 — **Verified** (confidence: high)

*Certainty of evidence: **moderate** — independently recomputed in a sandbox worker; only 1 verified citation(s).*

- *manual_review* → Verified: Recomputed per tumour type from Table S5: ovary 98.1%, liver 97.7%, stomach 72.1%, pancreas 72.0%, oesophagus 68.9%, colorectum 64.9%, lung 58.7%, breast 33.5%. Median of the eight = 70.4%, matching the reported 70%.
  - Reproduction: Positive/total per type from Table S5 (1005 cancers): Ov 53/54, Li 43/44, St 49/68, Pa 67/93, Es 31/45, CRC 252/388, Lu 61/104, Br 70/209. (worker `manual_recompute`)
  - [02_Cohen_2018_CancerSEEK | paper.pdf p.3] “98% in ovarian cancers to 33% in breast cancers”

### Claim 3 — **Verified** (confidence: high)

*Certainty of evidence: **moderate** — independently recomputed in a sandbox worker; only 1 verified citation(s).*

- *manual_review* → Verified: The five types without average-risk screening (ovary, liver, stomach, pancreas, oesophagus) give 68.9–98.1% in Table S5, i.e. 69–98% as reported.
  - Reproduction: Min 31/45 = 68.9% (oesophagus), max 53/54 = 98.1% (ovary). (worker `manual_recompute`)
  - [02_Cohen_2018_CancerSEEK | paper.pdf p.1] “The sensitivities ranged from 69 to 98% for the detection”

### Claim 4 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: Localisation results (Table S9–S10, supplementary methods) were not re-derived in this review; the supplementary methods PDF could not be obtained.
  - [02_Cohen_2018_CancerSEEK | paper.pdf p.1] “localized the cancer to a small number of anatomic sites in a median of 83% of the patients.”

## 4. Data and code check

**Verified**
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S1.csv: 66 rows × 7 cols parsed (122 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S10.csv: 11 rows × 9 cols parsed (49 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S11.csv: 35 rows × 4 cols parsed (56 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S2.csv: 1029 rows × 6 cols parsed (1024 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S3.csv: 44 rows × 4 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S4.csv: 1824 rows × 13 cols parsed (7268 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S5.csv: 1822 rows × 12 cols parsed (10704 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S6.csv: 1824 rows × 45 cols parsed (58214 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S7.csv: 158 rows × 11 cols parsed (765 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S8.csv: 629 rows × 12 cols parsed (4382 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_tables_S1_to_S11_xlsx__Table_S9.csv: 12 rows × 3 cols parsed (18 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)

**Failed**
- none

**Could not be run / not assessed**
- Data ↔ paper cross-check: data/supplementary_tables_S1_to_S11.xlsx [Table S7]: Raw-precision data (612 values, median 14 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_tables_S1_to_S11.xlsx [Table S9]: Raw-precision data (18 values, median 8 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_tables_S1_to_S11.xlsx [Table S10]: Raw-precision data (35 values, median 16 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_tables_S1_to_S11.xlsx [Table S11]: Raw-precision data (29 values, median 14 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.

## 5. Reporting gaps

**Documented problems**
- Sensitivity is strongly stage-dependent: recomputed from Table S5 it is 47.7% for stage I (95/199), 63.2% for stage II and 70.2% for stage III. The headline 70% median is driven by later-stage and high-sensitivity types and overstates performance for the early cancers a screening test targets.
- The design is case-control with known cancer patients and healthy volunteers; specificity and sensitivity in an average-risk screening population (with comorbidities and benign conditions) are likely lower.

**Missing information**
- The supplementary methods PDF and the exact cross-validation folds were not available in the supplied material, so the logistic-regression score cannot be retrained here.
- Some supplementary material listed by the authors could not be obtained. [02_Cohen_2018_CancerSEEK | README.md L8]
- No analysis code was supplied, so the computational pipeline could not be re-run.

## 6. Questions for the authors

1. What is the sensitivity for stage I disease by cancer type? Recomputed from Table S5 it is 47.7% overall.
2. How does specificity hold in controls with inflammatory or benign conditions that raise protein markers?
3. Were thresholds fixed before cross-validation, and how much did sensitivity vary across the 10 × 10 folds?
4. How were the 812 controls recruited and matched to the cancer cohort on age and sex?

## 7. Recommendation

**Major revision** — confidence: medium

The headline numbers reproduce exactly from the authors' own Table S5, which is a strength. But the case-control design (high risk of selection bias), the lack of external validation and stage-I sensitivity of about 48% mean the results do not yet support the implied screening use. These need to be addressed or clearly framed. [Calibrated from Major revision (high) to Major revision (medium) by rule: high risk of bias in: selection; 1 of 4 main claims could not be assessed.]

## Appendix A. Methods appraisal — STARD (diagnostic / prognostic accuracy studies)

| Item | Status | Note | Source |
|---|---|---|---|
| Index test described in detail | reported | 16-gene cfDNA panel plus 8 proteins, logistic-regression score. | — |
| Reference standard and its rationale | reported | Histologically confirmed cancer vs healthy volunteers. | — |
| Participant recruitment and spectrum | partially | Case-control spectrum; not a screening population. | — |
| Blinding of test readers | not_reported | Not described in the main text. | — |
| Pre-specified test thresholds | partially | Threshold set for >99% specificity within cross-validation. | — |
| 2x2 table or accuracy estimates with CIs | reported | Per-sample results in Table S5; sensitivities per type. | — |
| Independent validation set | not_reported | Cross-validation only, no external cohort. | — |
| Indeterminate results handling | partially | Samples below detection reported in tables. | — |
| Sample size rationale | not_reported | No formal sample-size justification. | — |
| Intended clinical use | reported | Screening for surgically resectable cancers. | — |

**Risk of bias**

| Domain | Judgement | Rationale |
|---|---|---|
| selection | high | Case-control design (diagnosed patients vs healthy volunteers) inflates accuracy. |
| measurement | low | Assays and scoring described; per-sample data released. |
| confounding | some_concerns | Age/sex matching of controls unclear. |
| missing_data | low | Per-sample results available for all reported samples. |
| selective_reporting | some_concerns | Median across types emphasised over stage-I sensitivity. |

**Threats to validity**

- Spectrum bias from case-control design
- No external validation cohort
- Low stage-I and breast-cancer sensitivity relative to headline figures

## Appendix B. Provenance and limitations of this review

- Language model provider: **Manual review (no language model)** (configured: manual review — not generated by the agent pipeline)
- Calls 0 · cache hits 0 · retries 0 · model fallbacks 0
- Cost (estimate): $0.0 · wall time 0.2s · 2026-12-09 22:23:28 AST · VeriPaper 0.3.0
- Citations machine-checked: 9 (rejected: 0)
- Estimated pipeline cost: $0.0164 · 50,879 in / 8,823 out tokens · ~11.0 min — Projection, not incurred: measured Gemini run on Strittmatter 1993 (gemini-3.5-flash-lite + gemini-3.8-flash) scaled by text size (34,212 chars, factor 1.25, capped at 2.5).
- ⚠ Claims, verdicts, appraisal and recommendation were written by a human reviewer, not by VeriPaper's agents. Statcheck, data cross-check, the data loader, the citation verifier, certainty scoring, calibration and rendering are VeriPaper's.
- ⚠ Recomputations were done by hand from the supplied tables; they are described in each assessment's 'Reproduction' line.

---
<sub>Generated by VeriPaper (Daniel Valdez). Model: manual review. Citations checked: 9, rejected: 0. Time: 0.2s · Cost: $0.0.</sub>
