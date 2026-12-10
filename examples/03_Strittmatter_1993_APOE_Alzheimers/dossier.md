# Review dossier — Apolipoprotein E: High-avidity binding to β-amyloid and increased frequency of type 4 allele in late-onset familial Alzheimer disease

`paper_id: 03_Strittmatter_1993_APOE_Alzheimers` · DOI: 10.1073/pnas.90.5.1977

| | |
|---|---|
| Study type | genetic association (case-control) + in vitro binding · field: neurogenetics / biochemistry |
| Reporting guideline | STREGA — completeness 30% |
| Reproducibility | partially reproduced (6 verified · 1 failed · 0 not run · 0 sandbox runs) |
| Language model | **Manual review (no language model)** — no calls |
| Recommendation | **Minor revision** (confidence: medium) |

## 1. Summary

Strittmatter et al. report that apolipoprotein E in cerebrospinal fluid binds synthetic βA4 (amyloid-β) peptide with high avidity, that ApoE immunoreactivity is present in senile plaques, vascular amyloid and neurofibrillary tangles, and that the APOE-ε4 allele is over-represented in late-onset familial Alzheimer disease (allele frequency 0.50 ± 0.06 in 30 index patients vs 0.16 ± 0.03 in 91 age-matched controls). They propose a functional role for the ApoE-ε4 isoform in disease pathogenesis.

## 2. Main claims

1. APOE-ε4 allele frequency is 0.50 ± 0.06 in 30 unrelated familial AD index patients vs 0.16 ± 0.03 in 91 age-matched controls (Z = 2.44, P = 0.014). — stated at [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.3]
2. The ε4 frequency across all 83 affected members of the 30 families (0.52) matches the one-per-family estimate, and control frequencies match a larger population study. — stated at [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.4]
3. ApoE in CSF binds synthetic βA4 peptide with high avidity, and amino acids 12–28 of βA4 are required. — stated at [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]
4. A functional role of the ApoE-ε4 isoform in the pathogenesis of late-onset familial AD is suggested. — stated at [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]

## 3. Evidence check

### Claim 1 — **Verified** (confidence: medium)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: The direction and size of the association are reproduced from the reported numbers, but the reported test statistic is not. Treating the ± values as standard errors of allele frequencies (they match: √(0.5·0.5/60)=0.065, √(0.16·0.84/182)=0.027), the difference gives Z = 0.34/√(0.06²+0.03²) = 5.07, and a two-proportion test on 60 vs 182 chromosomes gives an even larger Z. Z = 2.44 / P = 0.014 is internally consistent but does not follow from the stated frequencies. The association itself is therefore stronger than reported, not weaker.
  - Reproduction: Z from reported means ± SE = 5.07 (reported 2.44); SE of 0.50 with 60 alleles = 0.065, of 0.16 with 182 alleles = 0.027. (worker `manual_recompute`)
  - [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.3] “frequency found in the 91 controls (0.16 ± 0.03; Z = 2.44, P”
  - [03_Strittmatter_1993_APOE_Alzheimers | data/reported_e4_frequency_one_patient_per_family.csv row 3] “Age-matched unrelated study controls,91,0.16,0.03”
- ✔ automatic statistic check: Reported Z = 2.44, P = 0.014; recomputed P ∈ [0.0145, 0.0149] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]
- ✘ automatic statistic check: Reported 0.5 ± 0.06 vs 0.16 ± 0.03, Z = 2.44. (m1-m2)/sqrt(se1²+se2²) = 5.07 but the paper reports Z = 2.44; the ± values may be SDs not SEs, or a different test was used [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]
- ✔ automatic statistic check: Reported Z = 2.44, P = 0.014; recomputed P ∈ [0.0145, 0.0149] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.3]

### Claim 2 — **Verified** (confidence: medium)

*Certainty of evidence: **high** — independently recomputed in a sandbox worker.*

- *manual_review* → Verified: Table 1 gives ε4 = 0.52 in 166 chromosomes from 83 familial AD patients vs 0.16 in study controls and 0.14 in the reference population of 2000 chromosomes, consistent with the one-per-family estimate. Caveat: the 83 patients are relatives, so the 166 chromosomes are not independent and this table cannot be used for a standard test; the authors correctly base their test on one patient per family.
  - Reproduction: Table 1 ε4 frequencies re-read from the supplied CSV: 0.52 (FAD, 166 chr), 0.16 (controls, 182 chr), 0.14 (reference, 2000 chr). (worker `manual_recompute`)
  - [03_Strittmatter_1993_APOE_Alzheimers | data/table_1_allele_frequencies.csv row 4] “E4,0.52,166,0.16,182,0.14,2000”
  - [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.4] “Table 1. APOE alleles of 83 patients in 30 families with familial”

### Claim 3 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: Binding is shown with membrane-immobilised peptide assays and immunoblots (figures); no quantitative binding constants or raw densitometry are supplied, so 'high avidity' cannot be checked beyond the qualitative figures.
  - [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1] “Amino acids 12-28 of the flA4 peptide are required.”

### Claim 4 — **Cannot be assessed** (confidence: low)

*Certainty of evidence: **insufficient** — No verified evidence either way..*

- *manual_review* → Cannot be assessed: This is an interpretation, explicitly framed as a suggestion. Association plus co-localisation does not establish a pathogenic mechanism; nothing in the supplied material tests causality.
  - [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1] “A functional role ofthe apolipoprotein E-E4 isoform in the pathogenesis of”

## 4. Data and code check

**Verified**
- Statistic check (z) p.1: Reported Z = 2.44, P = 0.014; recomputed P ∈ [0.0145, 0.0149] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]
- Statistic check (z) p.3: Reported Z = 2.44, P = 0.014; recomputed P ∈ [0.0145, 0.0149] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.3]
- Data ↔ paper cross-check: data/reported_e4_frequency_one_patient_per_family.csv: 4/4 distinctive values of data/reported_e4_frequency_one_patient_per_family.csv appear in the paper text (pages: paper.pdf p.1). [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]
- Data ↔ paper cross-check: data/table_1_allele_frequencies.csv: 15/15 distinctive values of data/table_1_allele_frequencies.csv appear in the paper text (pages: paper.pdf p.1, paper.pdf p.4). [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.4] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.4] [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.4]
- Table readable: data_reported_e4_frequency_one_patient_per_family_csv.csv: 3 rows × 4 cols parsed (6 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)
- Table readable: data_table_1_allele_frequencies_csv.csv: 4 rows × 7 cols parsed (18 numeric cells). Readability only, not a reproduction. (worker `auto_loader`)

**Failed**
- Statistic check (diff_z) p.1: Reported 0.5 ± 0.06 vs 0.16 ± 0.03, Z = 2.44. (m1-m2)/sqrt(se1²+se2²) = 5.07 but the paper reports Z = 2.44; the ± values may be SDs not SEs, or a different test was used [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]

**Could not be run / not assessed**
- none

## 5. Reporting gaps

**Documented problems**
- The reported Z = 2.44 (P = 0.014) is inconsistent with the reported ε4 frequencies and their ± values; recomputation gives Z ≈ 5.1. The conclusion is unaffected (the association is stronger), but the statistic as printed cannot be reproduced. [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.3]
- Reported 0.5 ± 0.06 vs 0.16 ± 0.03, Z = 2.44. (m1-m2)/sqrt(se1²+se2²) = 5.07 but the paper reports Z = 2.44; the ± values may be SDs not SEs, or a different test was used [03_Strittmatter_1993_APOE_Alzheimers | paper.pdf p.1]

**Missing information**
- The statistical test behind Z = 2.44 is not named, and genotype counts (not only allele frequencies) are not reported, so Hardy–Weinberg equilibrium cannot be checked.
- Control ascertainment (source population, how age-matching was done, ancestry) is only briefly described.
- No analysis code was supplied, so the computational pipeline could not be re-run.

## 6. Questions for the authors

1. Which test produced Z = 2.44 and P = 0.014, and on what unit (people or chromosomes)? With the stated frequencies and SEs the difference corresponds to Z ≈ 5.
2. Are the ± values standard errors of allele frequencies? Please report genotype counts for cases and controls.
3. Were the 91 controls tested for Hardy–Weinberg equilibrium, and how were they matched to cases on age and ancestry?
4. Can the binding avidity be quantified (e.g. dissociation constants) rather than shown qualitatively?

## 7. Recommendation

**Minor revision** — confidence: medium

The headline genetic association is reproduced from the paper's own numbers and is, if anything, stronger than reported. The printed Z/P is not reproducible and the test is unnamed, and HWE, ancestry and genotype counts are missing. These are reporting fixes, not threats to the main finding. The mechanistic claims remain qualitative.

## Appendix A. Methods appraisal — STREGA (genetic association studies (STROBE extension))

| Item | Status | Note | Source |
|---|---|---|---|
| Case and control definitions | partially | Familial late-onset AD index cases defined; controls described as age-matched unrelated, with little detail. | — |
| Source population and selection of participants | partially | One random affected member per family; control source not described. | — |
| Genotyping method and quality control | partially | PCR-based restriction isotyping is named; no error rate or QC reported. | — |
| Hardy-Weinberg equilibrium assessed | not_reported | Not mentioned; genotype counts not given. | — |
| Population stratification / ancestry addressed | not_reported | Ancestry of cases and controls not reported. | — |
| Sample size and power | not_reported | No power calculation. | — |
| Statistical methods and multiple-testing correction | partially | Z and P reported, test unnamed; single primary hypothesis. | — |
| Effect sizes with confidence intervals | partially | Frequencies with ± values; no odds ratio or CI. | — |
| Replication cohort | partially | Control frequency compared with a published population; no independent case replication. | — |
| Missing data handling | not_reported | Not discussed. | — |

**Risk of bias**

| Domain | Judgement | Rationale |
|---|---|---|
| selection | some_concerns | Clinic-based familial cases vs loosely described controls. |
| measurement | low | Genotyping by an established PCR method. |
| confounding | some_concerns | Ancestry/stratification not addressed. |
| missing_data | unclear | Not reported. |
| selective_reporting | low | Single pre-stated association reported in full. |

**Threats to validity**

- Population stratification between cases and controls
- Small number of independent cases (30)
- Reported test statistic not reproducible from the summary data

## Appendix B. Provenance and limitations of this review

- Language model provider: **Manual review (no language model)** (configured: manual review — not generated by the agent pipeline)
- Calls 0 · cache hits 0 · retries 0 · model fallbacks 0
- Cost (estimate): $0.0 · wall time 0.1s · 2026-12-09 22:23:28 AST · VeriPaper 0.3.0
- Citations machine-checked: 21 (rejected: 0)
- Estimated pipeline cost: $0.0132 · 40,838 in / 7,081 out tokens · ~8.8 min — Projection, not incurred: measured Gemini run on Strittmatter 1993 (gemini-3.5-flash-lite + gemini-3.8-flash) scaled by text size (27,460 chars, factor 1.00, capped at 2.5).
- ⚠ Claims, verdicts, appraisal and recommendation were written by a human reviewer, not by VeriPaper's agents. Statcheck, data cross-check, the data loader, the citation verifier, certainty scoring, calibration and rendering are VeriPaper's.
- ⚠ Recomputations were done by hand from the supplied tables; they are described in each assessment's 'Reproduction' line.

---
<sub>Generated by VeriPaper (Daniel Valdez). Model: manual review. Citations checked: 21, rejected: 0. Time: 0.1s · Cost: $0.0.</sub>
