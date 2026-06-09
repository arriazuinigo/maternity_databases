# MIMO_score Risk Score - Corrected NHANES Configuration

This document explains the corrected NHANES risk-index implementation.

The score is now configured as a **general cardiovascular risk prototype among adult women with pregnancy history**. It no longer claims that public NHANES directly provides preeclampsia or gestational hypertension history.

## Corrected Cohort Definition

| Step | Column | Rule | Meaning | Status |
|---|---|---:|---|---|
| Unique person ID | `SEQN` | One row per unique `SEQN` after module merge | NHANES respondent sequence number | Valid |
| Female respondents | `RIAGENDR` | `RIAGENDR == 2` | Female respondent | Valid |
| Adult cohort | `RIDAGEYR` | `RIDAGEYR >= 20` | Adult respondent | Valid |
| Pregnancy-history cohort | `RHQ131` | `RHQ131 == 1` | Ever been pregnant | Valid |
| Recent postpartum proxy | `RHQ197` | `RHQ197 <= 12` when non-missing | Months since having baby, used only as timing proxy | Valid as proxy, not a diagnosis |

## Corrected Risk Score Elements

| Score element | Derived field | Raw NHANES column(s) | Meaning | Rule | Points |
|---|---|---|---|---|---:|
| Current hypertension | `current_htn` | `BPXSY1-3`, `BPXDI1-3`, `BPQ050A` | Measured BP plus current prescribed high-BP medication use | mean SBP >= 130 OR mean DBP >= 80 OR `BPQ050A == 1` | +2 |
| Diabetes history | `diabetes_hx` | `DIQ010` | Doctor told respondent she has diabetes | `DIQ010 == 1` | +1 |
| Gestational diabetes history | `gest_dm_hx` | `RHQ162` | Doctor told respondent she had diabetes while pregnant | `RHQ162 == 1` | +1 |
| Obesity | `obese` | `BMXBMI` | Body mass index, kg/m2 | `BMXBMI >= 30` | +1 |
| Dyslipidemia | `dyslipidemia` | `LBXTC`, `LBDHDD` | Total cholesterol and HDL cholesterol, mg/dL | total cholesterol >= 240 OR HDL < 50 | +1 |
| Depression symptoms | `depression_phq9_moderate` | `DPQ010-DPQ090` | PHQ-9 depression screener over the past 2 weeks | complete `phq9_score >= 10` | +1 |
| Elevated heart rate | `elevated_heart_rate` | `heart_rate_bpm_mean` from `BPXPLS` / `BPXOPLS1-3` | Average pulse / heart rate in beats per minute | `heart_rate_bpm_mean > 100` | +1 |
| Age 35-44 | age contribution | `RIDAGEYR` | Age in years | `35 <= RIDAGEYR <= 44` | +1 |
| Age 45+ | age contribution | `RIDAGEYR` | Age in years | `RIDAGEYR >= 45` | +2 |

## Depression Measurement Fields Included In Final Dataset

NHANES depression is person-level and can be merged by `SEQN`, so it is now included directly in `MIMO_score_output/nhanes_processed.csv`.

| Concept | Final dataset field(s) | Raw NHANES column(s) | Meaning | Used in score? |
|---|---|---|---|---|
| PHQ-9 item responses | `DPQ010-DPQ090` | `DPQ010-DPQ090` | Nine symptom-frequency questions scored 0-3 over the past 2 weeks | Indirectly |
| PHQ-9 completeness | `phq9_complete` | `DPQ010-DPQ090` | 1 when all nine PHQ-9 symptom items are present | No |
| PHQ-9 total score | `phq9_score` | `DPQ010-DPQ090` | Sum of all nine items, possible range 0-27 | Indirectly |
| PHQ-9 severity | `phq9_severity` | `phq9_score` | minimal, mild, moderate, moderately severe, severe | No |
| Depression screen positive | `depression_phq9_moderate` | `phq9_score` | Complete PHQ-9 score >=10 | Yes, +1 |

## Vital-Sign Measurement Fields Included In Final Dataset

These values are included in `MIMO_score_output/nhanes_processed.csv` and the combined/comparison outputs. Systolic and diastolic blood pressure affect the score through `current_htn`; heart rate affects the score only when mean pulse is >100 bpm.

| Concept | Final dataset field(s) | Raw NHANES column(s) | Unit | Low / average / high behavior | Used in score? |
|---|---|---|---|---|---|
| Systolic blood pressure | `systolic_bp_low`, `systolic_bp_mean`, `systolic_bp_high`; alias `mean_sbp` | `BPXSY1-4` and `BPXOSY1-3` when available | mmHg | Low is minimum reading, average is mean reading, high is maximum reading | Yes. `systolic_bp_mean >= 130` contributes to `current_htn` |
| Diastolic blood pressure | `diastolic_bp_low`, `diastolic_bp_mean`, `diastolic_bp_high`; alias `mean_dbp` | `BPXDI1-4` and `BPXODI1-3` when available | mmHg | Low is minimum reading, average is mean reading, high is maximum reading | Yes. `diastolic_bp_mean >= 80` contributes to `current_htn` |
| Heart rate / pulse | `heart_rate_bpm_low`, `heart_rate_bpm_mean`, `heart_rate_bpm_high`, `elevated_heart_rate` | `BPXPLS` and `BPXOPLS1-3` when available | bpm | Low is minimum pulse reading, average is mean pulse reading, high is maximum pulse reading | Yes, but only as +1 if average heart rate is >100 bpm |
| Beats per minute | Same as heart-rate fields | Same as heart-rate fields | bpm | Unit for pulse / heart-rate fields | Indirectly, through `heart_rate_bpm_mean > 100` |
| Blood pressure monitor | Not a score column | NHANES BP exam procedure / device context | n/a | Device/procedure metadata, not patient risk value | No |

## Explicitly Unavailable In Current NHANES Extract

| Clinical concept | Derived field | Current value | Why |
|---|---|---|---|
| Preeclampsia history | `preeclampsia_hx` | missing / unavailable | The downloaded public NHANES RHQ columns do not directly measure preeclampsia history. |
| Gestational hypertension history | `gest_htn_hx` | missing / unavailable | The downloaded public NHANES RHQ columns do not directly measure gestational hypertension history. |
| Any HDP history | `hdp_any` | missing / unavailable | Cannot be derived honestly without preeclampsia or gestational hypertension history. |

## Risk Tier Configuration

| Derived field | Rule | Meaning |
|---|---|---|
| `risk_score` | Sum of corrected weighted score elements | Additive general CVD risk prototype |
| `risk_tier = Low` | `risk_score` 0-2 | Lower risk by prototype score |
| `risk_tier = Moderate` | `risk_score` 3-5 | Intermediate risk by prototype score |
| `risk_tier = High` | `risk_score` 6+ | Higher risk by prototype score |

## Practical Interpretation

The corrected NHANES score can support exploratory analysis of:

- blood pressure risk
- diabetes and gestational diabetes history
- BMI / obesity
- cholesterol profile
- PHQ-9 depression symptoms
- age-related cardiovascular risk
- elevated heart rate / tachycardia proxy
- recent postpartum timing proxy

It should not be described as a validated hypertensive-disorders-of-pregnancy score. For preeclampsia or gestational hypertension, use another validated source such as clinical EHR data, PRAMS indicators, or FinnGen GWAS endpoint evidence.

## Heart Rate Weighting Rationale

The heart-rate contribution is intentionally small:

```text
heart_rate_bpm_mean > 100 bpm -> +1 point
```

This uses the common adult tachycardia threshold, but NHANES captures a single exam pulse rather than a repeated resting heart-rate pattern. For that reason, elevated heart rate is treated as a supporting risk signal, not as strongly as current hypertension.

## Depression Weighting Rationale

The depression contribution is also intentionally small:

```text
complete phq9_score >= 10 -> depression_phq9_moderate = 1 -> +1 point
```

PHQ-9 >=10 is a common screening threshold for clinically meaningful depressive symptoms, but NHANES measures symptoms over the past 2 weeks and is cross-sectional. For that reason, depression is treated as a supporting cardiovascular risk context signal rather than a dominant clinical diagnosis.

## Code Locations

| Purpose | File |
|---|---|
| NHANES column selection and derived score | `nhanes/pipeline.py` |
| NHANES summary statistics | `analysis.py` |
| Source comparison table | `prepare_comparison_datasets.py` |
| Processed output | `MIMO_score_output/nhanes_processed.csv` |



# FUTURE CVD
## FUTURE INDICATORS? --> NOT YET 
Yes, NHANES has indicators for “true CVD happened / diagnosed,” but **our current NHANES pipeline does not extract them yet**.

Right now [nhanes_processed.csv](/Users/arriazui/Downloads/master/maternity_databases/MIMO_score_output/nhanes_processed.csv) only has risk markers like BP, BMI, cholesterol, diabetes, heart rate, and derived risk tier. It does **not** include actual CVD history columns.

The NHANES module we need is **Medical Conditions (`MCQ`)**. It includes doctor-told history fields:

| CVD concept | NHANES column | Meaning | In our current processed CSV? |
|---|---:|---|---|
| Congestive heart failure | `MCQ160B` | Ever told had congestive heart failure | No |
| Coronary heart disease | `MCQ160C` | Ever told had coronary heart disease | No |
| Angina / angina pectoris | `MCQ160D` | Ever told had angina | No |
| Heart attack / myocardial infarction | `MCQ160E` | Ever told had heart attack | No |
| Stroke | `MCQ160F` | Ever told had stroke | No |

NHANES documents these as self/proxy-reported medical history interview data, and the codes use `1 = Yes`, `2 = No`, with refused/don’t know codes too. The 2015-2016 codebook includes all five CVD fields plus age when first told for each condition; 2021-2023 also includes the same CVD “ever told” fields. Sources: CDC NHANES MCQ 2015-2016 and 2021-2023 docs. ([wwwn.cdc.gov](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/MCQ_I.htm)) ([wwwn.cdc.gov](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/MCQ_L.htm))

The best derived field would be:

```text
cvd_history = any(
  MCQ160B == 1,  # heart failure
  MCQ160C == 1,  # coronary heart disease
  MCQ160D == 1,  # angina
  MCQ160E == 1,  # heart attack / MI
  MCQ160F == 1   # stroke
)
```

Important interpretation: this is **not a future event/outcome**. NHANES is cross-sectional, so it tells us “the patient reports they were previously told by a clinician they had CVD.” That is still very useful, but I would not put it into the same risk score as a normal risk factor. I’d use it as a separate flag: `existing_cvd_history`. If `existing_cvd_history = 1`, the patient is no longer just “at risk”; they already have reported CVD history.




FUTURE VERIFY : 
* indicators of preclamsia 
* indicators of depresion
* indicators of CVD or died ? 
