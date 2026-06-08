# HeartBloom Risk Score - NHANES Data Dictionary and Audit

This document explains how each current risk-score element is measured from the extracted NHANES data.

Important audit finding: the current risk score is useful as a prototype, but several reproductive-history variables are incorrectly interpreted in the pipeline. In particular, the current code does **not** reliably identify preeclampsia or gestational hypertension from NHANES.

## Current Cohort Definition

| Step | Current column | Current rule | Official / practical meaning | Status |
|---|---|---:|---|---|
| Unique person ID | `SEQN` | One row per unique `SEQN` after merge | NHANES respondent sequence number | Valid |
| Female respondents | `RIAGENDR` | `RIAGENDR == 2` | Female respondent | Valid |
| Pregnancy-history filter | `RHQ031` | `RHQ031 == 1` | **Had regular periods in past 12 months**, not ever pregnant | Incorrect filter |
| Correct pregnancy-history column | `RHQ131` | Should use `RHQ131 == 1` | Ever been pregnant | Recommended replacement |
| Current pregnancy | `RHD143` or `RIDEXPRG` | Not currently used | Current pregnancy status | Optional refinement |
| Recent postpartum proxy | `RHQ197` | Not correctly used now | Months since having baby | Useful only as postpartum timing, not preeclampsia |

## Current Risk Score Elements

| Score element | Derived field | Raw NHANES column(s) used now | Official meaning of raw data | Current rule | Points | Validity |
|---|---|---|---|---|---:|---|
| Preeclampsia history | `preeclampsia_hx` | `RHQ197` | Months ago respondent had baby | `RHQ197 == 1` | +3 | **Invalid**. This does not measure preeclampsia. |
| Gestational hypertension history | `gest_htn_hx` | `RHQ171` | Number of deliveries resulting in live birth | `RHQ171 == 1` | +2 | **Invalid**. This does not measure gestational hypertension. |
| Gestational diabetes history | `gest_dm_hx` | `RHQ074` | Tried for at least one year to become pregnant without becoming pregnant | `RHQ074 == 1` | +1 | **Invalid**. Correct NHANES column is likely `RHQ162`. |
| Current hypertension | `current_htn` | `BPXSY1-3`, `BPXDI1-3`, `BPQ040A` | Measured systolic/diastolic BP; ever told to take prescription for hypertension | mean SBP >= 130 OR mean DBP >= 80 OR `BPQ040A == 1` | +2 | Mostly valid, but `BPQ040A` is historical advice. `BPQ050A` would be better for current medication use. |
| Diabetes history | `diabetes_hx` | `DIQ010` | Doctor told respondent she has diabetes, excluding pregnancy-only diabetes for adult women | `DIQ010 == 1` | +1 | Valid for non-gestational diabetes. Borderline diabetes is not counted. |
| Obesity | `obese` | `BMXBMI` | Body mass index, kg/m2 | `BMXBMI >= 30` | +1 | Valid for adult obesity. Should restrict cohort to adult women if using adult BMI threshold. |
| Dyslipidemia | `dyslipidemia` | `LBXTC`, `LBDHDD` | Total cholesterol and direct HDL cholesterol in mg/dL | total cholesterol >= 240 OR HDL < 50 | +1 | Reasonable heuristic. Threshold is model-defined, not a NHANES diagnosis. |
| Age 35-44 | age contribution | `RIDAGEYR` | Age in years | `35 <= RIDAGEYR <= 44` | +1 | Valid model feature. |
| Age 45+ | age contribution | `RIDAGEYR` | Age in years | `RIDAGEYR >= 45` | +2 | Valid model feature. |

## Risk Tier Configuration

| Derived field | Rule | Meaning |
|---|---|---|
| `risk_score` | Sum of weighted score elements | Additive prototype CVD risk index |
| `risk_tier = Low` | `risk_score` 0-2 | Lower risk by prototype score |
| `risk_tier = Moderate` | `risk_score` 3-5 | Intermediate risk by prototype score |
| `risk_tier = High` | `risk_score` 6+ | Higher risk by prototype score |

## Recommended Corrected Configuration

| Goal | Recommended column(s) | Recommended rule | Notes |
|---|---|---|---|
| Unique patient/respondent | `SEQN` | Keep one row per `SEQN` | Already valid. |
| Female cohort | `RIAGENDR` | `RIAGENDR == 2` | Already valid. |
| Adult pregnancy-history cohort | `RIDAGEYR`, `RHQ131` | `RIDAGEYR >= 20` and `RHQ131 == 1` | Better than current `RHQ031` filter. |
| Recent postpartum subgroup | `RHQ197` | Example: `RHQ197 <= 12` or `RHQ197 <= 24` | Measures months since having baby. This is postpartum timing only. |
| Gestational diabetes | `RHQ162` | `RHQ162 == 1` | Replace current `RHQ074` usage. |
| Current hypertension | `BPXSY1-3`, `BPXDI1-3`, ideally `BPQ050A` | mean SBP >= 130 OR mean DBP >= 80 OR currently taking HBP medication | Current code uses `BPQ040A`; add `BPQ050A` to improve this. |
| Diabetes history | `DIQ010` | `DIQ010 == 1` | Keep. |
| Obesity | `BMXBMI` | `BMXBMI >= 30` | Keep for adults. |
| Dyslipidemia | `LBXTC`, `LBDHDD` | total cholesterol >= 240 OR HDL < 50 | Keep as heuristic. |
| Preeclampsia history | Not currently available in these public NHANES columns | Do not derive from `RHQ197` | Use PRAMS, FinnGen, a clinical EHR dataset, or another validated source. |
| Gestational hypertension history | Not currently available in these public NHANES columns | Do not derive from `RHQ171` | Use PRAMS, FinnGen, a clinical EHR dataset, or another validated source. |

## Practical Interpretation

The current NHANES score can support a **general cardiovascular risk prototype** using measured BP, BMI, cholesterol, age, and diabetes.

It should **not** yet be presented as a validated hypertensive-disorders-of-pregnancy score, because the current preeclampsia and gestational hypertension fields are not correctly measured from NHANES.

The next code fix should be:

1. Replace the cohort filter `RHQ031 == 1` with `RHQ131 == 1`.
2. Replace `gest_dm_hx = RHQ074 == 1` with `gest_dm_hx = RHQ162 == 1`.
3. Remove or mark `preeclampsia_hx` and `gest_htn_hx` as unavailable in NHANES unless a validated source column is added.
4. Add `BPQ050A` for current hypertension medication use if available.
5. Recalculate `risk_score` and regenerate `nhanes_processed.csv`.

## Source Notes

- NHANES `RHQ_J` reproductive health codebook: `RHQ031` is regular periods in past 12 months, `RHQ131` is ever been pregnant, `RHQ162` is diabetes during pregnancy, `RHQ171` is live-birth deliveries, and `RHQ197` is months since having baby.
- NHANES `BPQ_J` codebook: `BPQ040A` is being told to take prescribed medicine for hypertension; `BPQ050A` is current prescribed HBP medication use.
- NHANES `BPX_J` codebook: `BPXSY1-3` and `BPXDI1-3` are repeated measured systolic and diastolic blood-pressure readings.
- NHANES `TCHOL_J`, `HDL_J`, `DIQ_J`, and `BMX_J` codebooks define total cholesterol, HDL cholesterol, diabetes diagnosis, and BMI respectively.
