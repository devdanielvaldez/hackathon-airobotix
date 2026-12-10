# Review dossier — Single-cell transcriptomic analysis of Alzheimer's disease

`paper_id: 05_Mathys_2019_Alzheimers_Single_Cell` · DOI: 10.1038/s41586-019-1195-2

| | |
|---|---|
| Study type | single-nucleus RNA-seq, case-control (post-mortem) · field: neuroscience / single-cell genomics |
| Reporting guideline | OMICS — completeness 70% |
| Reproducibility | partially reproduced (32 verified · 0 failed · 16 not run · 0 sandbox runs) |
| Language model | **Manual review (no language model)** — no calls |
| Recommendation | **Minor revision** (confidence: low) |

## 1. Summary

Mathys et al. profiled 80,660 single-nucleus transcriptomes from prefrontal cortex of 48 ROSMAP participants with and without Alzheimer pathology. Across six major cell types they identify pathology-associated subpopulations (including myelination- and inflammation-related states), report that the strongest changes appear early in pathological progression, that female cells are over-represented in disease-associated subpopulations, and that myelination-related processes are recurrently perturbed.

## 2. Main claims

1. 80,660 single-nucleus transcriptomes from the prefrontal cortex of 48 individuals (24 AD-pathology, 24 no-pathology) were analysed. — stated at [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1]
2. Pathology-associated subpopulations exist across six major cell types, with the strongest changes early in pathological progression. — stated at [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1]
3. Female cells are over-represented in disease-associated subpopulations and transcriptional responses differ between sexes. — stated at [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1]
4. Myelination-related processes are recurrently perturbed in multiple cell types. — stated at [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1]

## 3. Evidence check

### Claim 1 — **Verified** (confidence: medium)

*Certainty of evidence: **moderate** — independently recomputed in a sandbox worker; only 1 verified citation(s).*

- *manual_review* → Verified: Supplementary Table 1 lists 48 individuals: 24 with pathologic AD diagnosis 'YES' and 24 'NO', each group 12 female / 12 male — the design is balanced as stated. However, the per-individual nuclei table (Supplementary Table 3, 'Nuclei_quality') lists 47 individuals totalling 79,697 nuclei, not 48 / 80,660; the gap (963 nuclei, one individual) could not be reconciled from the supplied files.
  - Reproduction: S1: 48 rows, AD 24 (12F/12M), no-AD 24 (12F/12M). S3 Nuclei_quality: 47 rows, Σ total nuclei = 79,697. (worker `manual_recompute`)
  - [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1] “We selected 24 individuals with high levels of β-amyloid and other”

### Claim 2 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: Subpopulation discovery depends on clustering of the raw count matrix, which is on Synapse under access terms and not in the package. Marker tables (S6) are consistent with the described subpopulations but cannot validate the clustering or the 'early' timing claim.
  - [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1] “The strongest disease-associated changes appeared early in pathological progression”

### Claim 3 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: Requires cell-level sex and subpopulation assignments. With 12 women and 12 men per group, sex differences at the level of individuals rest on small numbers, and cell-level tests risk pseudo-replication (many cells per person).
  - [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1] “we found that female cells were overrepresented in disease-associated subpopulations”

### Claim 4 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: Supported by GO enrichment tables (S4) in the supplied files, but these are downstream of the inaccessible differential-expression analysis.
  - [05_Mathys_2019_Alzheimers_Single_Cell | paper.pdf p.1] “myelination-related processes were recurrently perturbed in multiple cell types”

## 4. Data and code check

**Verified**
- Table readable: data_supplementary_table_01_xlsx__S1.csv: 49 rows × 10 cols parsed (324 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_01_xlsx__Summary.csv: 7 rows × 2 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Ast.csv: 13551 rows × 31 cols parsed (224524 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Ex.csv: 16968 rows × 31 cols parsed (280247 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__In.csv: 15504 rows × 31 cols parsed (254892 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Mic.csv: 10522 rows × 31 cols parsed (167040 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Oli.csv: 14725 rows × 31 cols parsed (226440 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Opc.csv: 13266 rows × 31 cols parsed (222045 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__Summary_table.csv: 18 rows × 3 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__bulk_comparison.csv: 8 rows × 4 cols parsed (18 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_02_xlsx__single_cell_model_comparisons.csv: 31 rows × 12 cols parsed (140 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_03_xlsx__Nuclei_quality.csv: 49 rows × 5 cols parsed (188 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_03_xlsx__TableT3_Toupdate.csv: 49 rows × 16 cols parsed (576 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M1.csv: 83 rows × 9 cols parsed (164 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M10.csv: 138 rows × 9 cols parsed (274 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M2.csv: 240 rows × 9 cols parsed (478 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M3.csv: 206 rows × 9 cols parsed (410 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M4.csv: 799 rows × 9 cols parsed (1596 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M5.csv: 195 rows × 9 cols parsed (388 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M6.csv: 81 rows × 9 cols parsed (160 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M7.csv: 276 rows × 9 cols parsed (550 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M8.csv: 285 rows × 9 cols parsed (568 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__GO_enrichment_analysis_M9.csv: 171 rows × 9 cols parsed (340 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__Gene_trait_correlation_modules.csv: 1474 rows × 29 cols parsed (2477 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_04_xlsx__Overlap_GWAS_and_Modules.csv: 88 rows × 3 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_05_xlsx__TableT5.csv: 43 rows × 15 cols parsed (574 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_06_xlsx__Subpopulation_markers.csv: 9366 rows × 10 cols parsed (18767 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_07_xlsx__Overlap_Mic1_and_DAM.csv: 231 rows × 3 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_07_xlsx__Overlap_Mic1_and_LRM.csv: 482 rows × 3 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_07_xlsx__Overlap_Mic1_and_aged_microglia.csv: 1145 rows × 3 cols parsed (2 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_08_xls__S8.csv: 38 rows × 16 cols parsed (468 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_supplementary_table_08_xls__Summary.csv: 13 rows × 2 cols parsed (0 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)

**Failed**
- none

**Could not be run / not assessed**
- Data ↔ paper cross-check: data/supplementary_table_01.xlsx [S1]: Raw-precision data (138 values, median 15 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_02.xlsx [single-cell_model_comparisons]: Raw-precision data (130 values, median 8 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_02.xlsx [bulk_comparison]: Raw-precision data (17 values, median 15 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_03.xlsx [TableT3_Toupdate]: Raw-precision data (277 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_03.xlsx [Nuclei_quality]: Raw-precision data (147 values, median 9 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M1]: Raw-precision data (169 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M2]: Raw-precision data (717 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M3]: Raw-precision data (615 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M5]: Raw-precision data (575 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M6]: Raw-precision data (181 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M7]: Raw-precision data (825 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M8]: Raw-precision data (852 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M9]: Raw-precision data (487 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_04.xlsx [GO enrichment analysis M10]: Raw-precision data (353 values, median 10 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_05.xlsx [TableT5]: Raw-precision data (99 values, median 25 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.
- Data ↔ paper cross-check: data/supplementary_table_08.xls [S8]: Raw-precision data (468 values, median 16 decimals): not a transcription of a paper table, so text matching does not apply; needs re-analysis.

## 5. Reporting gaps

**Documented problems**
- Supplementary Table 3 (nuclei quality) covers 47 individuals and 79,697 nuclei, while the paper reports 48 individuals and 80,660 nuclei.
- Cell-level statistics with tens of thousands of nuclei from 48 donors risk pseudo-replication; donor-level (pseudobulk) confirmation of the key differential results is needed.

**Missing information**
- Raw single-nucleus count matrices are on Synapse under access terms and were not available, so clustering and differential expression could not be reproduced.
- No analysis code was supplied, so the computational pipeline could not be re-run.

## 6. Questions for the authors

1. Which individual is missing from Supplementary Table 3, and does 79,697 vs 80,660 reflect a filtering step?
2. Do the sex-specific and AD-associated differential expression results hold in a donor-level (pseudobulk) model?
3. How robust are the subpopulation definitions to clustering resolution and batch?
4. What supports the 'early' timing claim beyond cross-sectional comparison across pathology levels?

## 7. Recommendation

**Minor revision** — confidence: low

The cohort design is reproduced from Supplementary Table 1, but the core single-cell findings cannot be reproduced without the access-controlled count matrices, and a donor/nuclei count discrepancy appears in Supplementary Table 3. Confidence is low because most claims could not be assessed here.

## Appendix A. Methods appraisal — OMICS (high-throughput omics / sequencing studies (MINSEQE-style))

| Item | Status | Note | Source |
|---|---|---|---|
| Sample description and metadata | reported | Age, sex, education, pathology per donor in Supplementary Table 1. | — |
| Library preparation and sequencing platform | reported | Droplet-based single-nucleus RNA-seq. | — |
| Raw data deposited (accession) | reported | Synapse syn18485175 (access-controlled). | — |
| Processing pipeline and software versions | partially | Described in methods; versions not verified here. | — |
| Quality control and filtering criteria | reported | Mitochondrial-ratio QC table (S3). | — |
| Normalisation and batch-effect handling | partially | Described; not reproducible without raw data. | — |
| Statistical model for differential analysis | partially | Cell-level and individual-level models mentioned. | — |
| Multiple-testing correction | reported | FDR-adjusted results in supplementary tables. | — |
| Independent validation | partially | Bulk RNA-seq comparison and immunohistochemistry. | — |
| Code availability | not_reported | No code in the supplied package. | — |

**Risk of bias**

| Domain | Judgement | Rationale |
|---|---|---|
| selection | some_concerns | Extreme-group selection (high vs no pathology) from ROSMAP. |
| measurement | low | Standardised neuropathology. |
| confounding | some_concerns | Age at death 90+ common; sex balanced by design. |
| missing_data | some_concerns | QC table covers 47 of 48 donors. |
| selective_reporting | low | Extensive supplementary tables. |

**Threats to validity**

- Pseudo-replication in cell-level tests
- Cross-sectional design for temporal claims
- Raw data access-restricted

## Appendix B. Provenance and limitations of this review

- Language model provider: **Manual review (no language model)** (configured: manual review — not generated by the agent pipeline)
- Calls 0 · cache hits 0 · retries 0 · model fallbacks 0
- Cost (estimate): $0.0 · wall time 1.5s · 2026-12-09 22:23:30 AST · VeriPaper 0.3.0
- Citations machine-checked: 8 (rejected: 0)
- Estimated pipeline cost: $0.033 · 102,140 in / 17,712 out tokens · ~22.0 min — Projection, not incurred: measured Gemini run on Strittmatter 1993 (gemini-3.5-flash-lite + gemini-3.8-flash) scaled by text size (130,472 chars, factor 2.50, capped at 2.5).
- ⚠ Claims, verdicts, appraisal and recommendation were written by a human reviewer, not by VeriPaper's agents. Statcheck, data cross-check, the data loader, the citation verifier, certainty scoring, calibration and rendering are VeriPaper's.
- ⚠ Recomputations were done by hand from the supplied tables; they are described in each assessment's 'Reproduction' line.

---
<sub>Generated by VeriPaper (Daniel Valdez). Model: manual review. Citations checked: 8, rejected: 0. Time: 1.5s · Cost: $0.0.</sub>
