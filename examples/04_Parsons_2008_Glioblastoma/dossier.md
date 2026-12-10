# Review dossier — An Integrated Genomic Analysis of Human Glioblastoma Multiforme

`paper_id: 04_Parsons_2008_Glioblastoma` · DOI: 10.1126/science.1164382

| | |
|---|---|
| Study type | genomic discovery study (sequencing + copy number) with survival analysis · field: cancer genomics |
| Reporting guideline | OMICS — completeness 50% |
| Reproducibility | partially reproduced (3 verified · 0 failed · 1 not run · 0 sandbox runs) |
| Language model | **Manual review (no language model)** — no calls |
| Recommendation | **Major revision** (confidence: medium) |

## 1. Summary

Parsons et al. sequenced 20,661 protein-coding genes and profiled copy number and expression in glioblastoma, identifying recurrent alterations in known pathways and a novel recurrent mutation in IDH1. IDH1 mutations were found in about 12% of patients, mostly in young patients and secondary GBMs, and were associated with markedly longer overall survival.

## 2. Main claims

1. Point mutations in IDH1 were found in 12% of GBM patients. — stated at [04_Parsons_2008_Glioblastoma | paper.pdf p.1]
2. IDH1 mutations occurred in a large fraction of young patients and most patients with secondary GBM, and were associated with increased overall survival. — stated at [04_Parsons_2008_Glioblastoma | paper.pdf p.1]
3. CDKN2A, TP53, EGFR and PTEN are the most frequently altered genes. — stated at [04_Parsons_2008_Glioblastoma | data/table_2_frequently_altered_genes.csv]

## 3. Evidence check

### Claim 1 — **Verified** (confidence: medium)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Table 2 gives IDH1 point mutations in 12/105 tumours = 11.4%. The abstract's '12%' is a rounded-up value; the table itself prints 11%. Substantively consistent.
  - Reproduction: 12/105 = 11.43%. (worker `manual_recompute`)
  - [04_Parsons_2008_Glioblastoma | paper.pdf p.1] “isocitrate dehydrogenase 1 (IDH1) in 12% of GBM”
  - [04_Parsons_2008_Glioblastoma | data/table_2_frequently_altered_genes.csv row 9] “IDH1,12/105,11,0/22,0,0/22,0,11,<0.01”

### Claim 2 — **Verified** (confidence: low)

*Certainty of evidence: **moderate** — independently recomputed in a sandbox worker; low reviewer confidence.*

- *manual_review* → Verified: The supplied survival summary shows median OS 3.8 years (IDH1-mutant, n = 11) vs 1.1 years (wild type, n = 79). The direction is reproduced, but with 11 mutants, and mutants being younger and mostly secondary GBM, the survival difference is confounded by age and tumour subtype; no adjusted analysis or CI is in the supplied data.
  - Reproduction: Median OS ratio 3.8 / 1.1 ≈ 3.5×; n = 90 in survival analysis. (worker `manual_recompute`)
  - [04_Parsons_2008_Glioblastoma | data/figure_2_idh1_survival_summary.csv row 2] “Mutant,11,3.8”
  - [04_Parsons_2008_Glioblastoma | paper.pdf p.1] “Mutations in IDH1 occurred in a large fraction”

### Claim 3 — **Verified** (confidence: medium)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Table 2 ordering by any-alteration frequency is CDKN2A 50%, TP53 40%, EGFR 37%, PTEN 30%. EGFR 14% + 23% = 37% adds up. Caveat: percentages combine point mutations over 105 tumours with copy-number changes over 22, so 'any alteration' mixes denominators.
  - Reproduction: Re-ranked Table 2 by any_alteration_pct; checked EGFR sum. (worker `manual_recompute`)
  - [04_Parsons_2008_Glioblastoma | data/table_2_frequently_altered_genes.csv row 2] “CDKN2A,0/22,0,0/22,0,11/22,50,50,<0.01”
  - [04_Parsons_2008_Glioblastoma | data/table_2_frequently_altered_genes.csv row 4] “EGFR,15/105,14,5/22,23,0/22,0,37,<0.01”

## 4. Data and code check

**Verified**
- Data ↔ paper cross-check: data/table_2_frequently_altered_genes.csv: 4/4 distinctive values of data/table_2_frequently_altered_genes.csv appear in the paper text (pages: paper.pdf p.4, paper.pdf p.9). [04_Parsons_2008_Glioblastoma | paper.pdf p.9] [04_Parsons_2008_Glioblastoma | paper.pdf p.4] [04_Parsons_2008_Glioblastoma | paper.pdf p.9]
- Table readable: data_figure_2_idh1_survival_summary_csv.csv: 3 rows × 3 cols parsed (4 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_table_2_frequently_altered_genes_csv.csv: 11 rows × 9 cols parsed (44 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)

**Failed**
- none

**Could not be run / not assessed**
- Binary data: data/ParsonsGBM08.rda: Format not parsed natively (e.g. R .rda); needs an R worker.

## 5. Reporting gaps

**Documented problems**
- The IDH1 survival association rests on 11 mutant patients and is confounded by age and secondary-GBM status (both reported by the authors); the univariate median comparison cannot attribute survival to IDH1 itself. [04_Parsons_2008_Glioblastoma | data/figure_2_idh1_survival_summary.csv row 3]
- 'Any alteration' percentages in Table 2 combine point-mutation rates (n = 105) with copy-number rates (n = 22).

**Missing information**
- The processed Bioconductor data in the folder (binary R format) could not be parsed here without an R worker.
- No analysis code was supplied, so the computational pipeline could not be re-run.

## 6. Questions for the authors

1. Does IDH1 remain associated with survival after adjusting for age and secondary vs primary GBM?
2. Can you report hazard ratios with confidence intervals for the IDH1 survival comparison?
3. Why do 'any alteration' frequencies combine denominators of 105 and 22 tumours?

## 7. Recommendation

**Major revision** — confidence: medium

The discovery of recurrent IDH1 mutations and the alteration frequencies are reproduced from the supplied tables. The survival claim is directionally reproduced but rests on 11 patients and is confounded by age and subtype; it should be framed as an association pending adjusted analysis. [Calibrated from Minor revision (medium) to Major revision (medium) by rule: high risk of bias in: confounding.]

## Appendix A. Methods appraisal — OMICS (high-throughput omics / sequencing studies (MINSEQE-style))

| Item | Status | Note | Source |
|---|---|---|---|
| Sample description and metadata | partially | Discovery and prevalence sets described; clinical metadata limited in supplied files. | — |
| Library preparation and sequencing platform | reported | Sanger sequencing of 20,661 genes. | — |
| Raw data deposited (accession) | partially | Processed data available; raw traces not in the supplied package. | — |
| Processing pipeline and software versions | partially | Mutation-calling approach described at high level. | — |
| Quality control and filtering criteria | partially | Validation of mutations by re-sequencing described. | — |
| Normalisation and batch-effect handling | not_reported | Not discussed for copy number/expression. | — |
| Statistical model for differential analysis | partially | Passenger probability model reported. | — |
| Multiple-testing correction | partially | Passenger probabilities account for gene size; no explicit FDR. | — |
| Independent validation | reported | Prevalence screen in 83 additional tumours. | — |
| Code availability | not_reported | No analysis code supplied. | — |

**Risk of bias**

| Domain | Judgement | Rationale |
|---|---|---|
| selection | some_concerns | Tumour set mixes primary and secondary GBM; xenografts in discovery. |
| measurement | low | Mutations validated. |
| confounding | high | IDH1 survival analysis unadjusted for age and subtype. |
| missing_data | unclear | Survival analysis on 90 of 105 patients. |
| selective_reporting | low | Gene-level results reported comprehensively. |

**Threats to validity**

- Confounding of IDH1 survival effect by age and secondary GBM
- Small discovery set (22)
- Mixed denominators in alteration frequencies

## Appendix B. Provenance and limitations of this review

- Language model provider: **Manual review (no language model)** (configured: manual review — not generated by the agent pipeline)
- Calls 0 · cache hits 0 · retries 0 · model fallbacks 0
- Cost (estimate): $0.0 · wall time 0.3s · 2026-12-09 22:23:29 AST · VeriPaper 0.3.0
- Citations machine-checked: 13 (rejected: 0)
- Estimated pipeline cost: $0.0187 · 57,928 in / 10,045 out tokens · ~12.5 min — Projection, not incurred: measured Gemini run on Strittmatter 1993 (gemini-3.5-flash-lite + gemini-3.8-flash) scaled by text size (38,952 chars, factor 1.42, capped at 2.5).
- ⚠ Claims, verdicts, appraisal and recommendation were written by a human reviewer, not by VeriPaper's agents. Statcheck, data cross-check, the data loader, the citation verifier, certainty scoring, calibration and rendering are VeriPaper's.
- ⚠ Recomputations were done by hand from the supplied tables; they are described in each assessment's 'Reproduction' line.

---
<sub>Generated by VeriPaper (Daniel Valdez). Model: manual review. Citations checked: 13, rejected: 0. Time: 0.3s · Cost: $0.0.</sub>
