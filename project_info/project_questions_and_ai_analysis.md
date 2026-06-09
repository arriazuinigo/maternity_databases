# MIMO Project — Questions, Answers, and AI Analysis Documentation

---

## 1. What Is MIMO?

MIMO is a postpartum cardiovascular risk monitoring product. It combines a weighted pillow with an integrated blood pressure monitor and a companion mobile application. The goal is to help women who had high-risk pregnancies monitor their cardiovascular health at home after delivery, turning routine measurements into actionable insights for both the user and her clinicians.

The product addresses three gaps identified in current healthcare:

1. **Clinical gap** — the medical link between pregnancy complications and later cardiovascular disease is under-recognized.
2. **Emotional gap** — mental health (anxiety, stress, postpartum challenges) is strongly linked to cardiovascular disease but is not included in long-term follow-up.
3. **System gap** — conditions such as pre-eclampsia are powerful predictors of cardiovascular disease, but these diagnoses are typically lost after pregnancy ends.

---

## 2. What Is the Business Model?

- **B2C model** with two revenue streams:
  - MIMO weighted pillow — 100 EUR one-time purchase.
  - Premium app subscription — 350 EUR (monthly), offering a more personalized experience.
- **Funding ask:** 200,000 EUR to finish development, validate the product, build infrastructure, and market it.

---

## 3. What Data Does the App Collect?

Core measurements collected through the blood pressure monitor and app:

- Systolic blood pressure (mmHg)
- Diastolic blood pressure (mmHg)
- Heart rate / pulse (bpm)
- Weight, medication, insulin tracking
- Mental health / mood tracking (using standardized scales such as EPDS)

Future integrations under consideration: Google/Apple Health sync, sleep, steps, height.

---

## 4. Where Is Data Stored and How Is It Protected?

- All user data is stored within the UK in GDPR-compliant cloud infrastructure.
- Data is encrypted in transit and at rest with least-privilege access — no advertiser access.
- UK GDPR applies (equivalent to EU GDPR, derived from the same framework). For any EU users, the same protections apply.
- Regulated by the **ICO** (Information Commissioner's Office).
- Mental health data (EPDS screening) falls under **special-category health data** under UK GDPR Article 9 and requires separate, granular consent.
- Users have full rights: access, rectification, erasure, and portability. Deletion on request is built into the retention policy.
- A **DPIA** (Data Protection Impact Assessment) has been conducted for high-risk processing of special-category health data.

---

## 5. Key Questions Raised by the Jury

| Question | Summary of Answer |
|---|---|
| Is the product for pregnant or postpartum women? | Postpartum. The pillow may be introduced during pregnancy to build the habit, but the core follow-up begins after delivery. |
| How will it be accepted by mothers? | The weighted pillow addresses anxiety around measurements. Reviews from high-risk mothers show stress about understanding numbers at home. MIMO aims to make the daily measurement routine calmer and more accessible. |
| What is the originality beyond existing BP monitors? | The automatic connection between the device and the app, eliminating manual recording. Personalized insights, recommendations, and emotional/mood tracking via standardized scales — none of which existing BP apps offer for this specific population. |
| Unfair advantage / competitive moat? | The cardiovascular risk score built from this specific population's reference ranges. Emotional tracking with standardized scales. The combination of clinical follow-up and emotional support in one product. Data accumulation over time. |
| How will clinicians use the data? | Long-term vision: integration into clinical workflows so clinicians can access patient data before appointments and take preventive action. |

---

## 6. How, When, and Which AI Analysis Was Implemented in This Repository

### 6.1 Purpose of the Repository

This repository (`maternity_databases`) is the **data science and AI analysis backend** for the MIMO project. It implements the cardiovascular risk score (MIMO_SCORE) that sits behind the MIMO app. The repository does not contain the mobile application code — it contains the data pipelines, risk scoring logic, and machine learning models that power the risk analysis.

### 6.2 When Was Each AI Component Implemented?

The implementation followed a progressive, layered approach:

| Phase | What Was Built | Key Files |
|---|---|---|
| **Phase 1 — Data extraction** | Automated pipelines to download and process public health datasets (NHANES, PRAMS, FinnGen) covering 2015–2026 cycles. | `MIMO_score_cdc_pipeline.py`, `nhanes/pipeline.py`, `prams/pipeline.py`, `finngen/pipeline.py` |
| **Phase 2 — Rule-based risk score** | A hand-built additive risk index (MIMO_SCORE) combining hypertension, diabetes, gestational diabetes, obesity, dyslipidemia, depression (PHQ-9), heart rate, and age into Low / Moderate / High tiers. | `MIMO_score_cdc_pipeline.py`, `my_info/risk_score.md` |
| **Phase 3 — Logistic regression comparison** | A binary logistic regression model predicting the rule-based "High" tier from NHANES features, used to compare a statistical approach against the hand-built score. | `logistic_risk_model.py` |
| **Phase 4 — Full model suite** | Four additional model families implemented and compared against the rule-based tiers. | `models/ordinal_logistic/model.py`, `models/gradient_boosting/model.py`, `models/explainable_gam/model.py`, `models/kmeans/model.py` |
| **Phase 5 — Cross-source comparison and analysis** | Harmonization of all three datasources, normalized comparison datasets, population-level analysis, and visualization. | `combine_datasources.py`, `prepare_comparison_datasets.py`, `analysis.py`, `my_info/risk_score_population_analysis.py` |

### 6.3 Which AI / Machine Learning Techniques Were Used?

| Model / Technique | Type | Role in the Project | Result |
|---|---|---|---|
| **Rule-based MIMO_SCORE** | Classical AI (rules/logic) | Baseline risk index. Additive point system based on clinical thresholds. | 8,703 women scored; 31.1% Low, 49.5% Moderate, 19.3% High |
| **Binary logistic regression** | Traditional ML (supervised) | Compares a learned statistical weighting against the rule-based score for High vs Not High classification. | AUC 0.9795, accuracy 0.9375, F1 0.8415 |
| **Ordinal logistic regression** | Traditional ML (supervised) | Direct ordered classifier for the 3 risk tiers (Low / Moderate / High). Chosen for interpretability in a medical context. | Accuracy 0.8639, macro F1 0.8610 |
| **Calibrated gradient boosting** | Traditional ML (supervised, ensemble) | Nonlinear ML benchmark. Handles complex interactions between BP, BMI, age, cholesterol, depression, diabetes. | Accuracy 0.7201, macro F1 0.6702 |
| **Explainable GAM (additive model)** | Traditional ML (supervised, interpretable) | Best-performing model. Balances nonlinear feature effects with full interpretability — feature shapes can be shown to clinicians. | Accuracy 0.9200, macro F1 0.9143 |
| **K-means clustering** | Traditional ML (unsupervised) | Exploratory only. Discovers natural maternal-risk phenotypes / subgroups without predefined labels. | Accuracy 0.4598 after cluster-to-tier mapping (not suitable as a classifier) |

### 6.4 How Was the AI Analysis Implemented?

**Data layer:**

- **NHANES** (National Health and Nutrition Examination Survey): the main person-level modeling dataset. 8,703 adult female respondents with pregnancy history across 4 survey cycles (2015–2023). Provides blood pressure, heart rate, BMI, cholesterol, diabetes history, gestational diabetes history, PHQ-9 depression screening, and demographics.
- **PRAMS** (Pregnancy Risk Assessment Monitoring System): aggregate population-level surveillance indicators for pregnancy/postpartum context (63,055 indicator rows).
- **FinnGen**: genetic endpoint context for hypertensive disorders of pregnancy (pre-eclampsia, gestational hypertension).

**Score construction:**

The MIMO_SCORE is an additive point system:

| Risk Factor | Points | Threshold |
|---|---:|---|
| Current hypertension (SBP ≥ 130, DBP ≥ 80, or BP medication) | +2 | Highest weight — strongest CVD predictor |
| Diabetes history | +1 | Doctor-diagnosed |
| Gestational diabetes history | +1 | During pregnancy |
| Obesity (BMI ≥ 30) | +1 | — |
| Dyslipidemia (total cholesterol ≥ 240 or HDL < 50) | +1 | — |
| Depression (PHQ-9 ≥ 10) | +1 | Moderate or higher symptoms |
| Elevated heart rate (> 100 bpm) | +1 | Tachycardia threshold |
| Age 35–44 | +1 | — |
| Age 45+ | +2 | — |

Risk tiers: **Low** (0–2), **Moderate** (3–5), **High** (6+).

**Model selection rationale (documented in `model_selection.md`):**

The model selection followed clinical prediction model guidelines (TRIPOD+AI, PROBAST+AI, FDA ML transparency guidance). Priority was given to:

1. **Calibration** — not just AUC.
2. **External validation** potential.
3. **Bias/fairness checks** by age, race/ethnicity, pregnancy history, and postpartum status.
4. **Interpretability** for clinicians.
5. **Honest labeling** — the current target is the rule-based risk tier, not true future CVD events.

**Best model:** The Explainable GAM-like additive model was selected as the best 3-tier classifier (accuracy 0.9200, macro F1 0.9143) because it provides the strongest performance while preserving interpretable, per-feature shape outputs that clinicians can review.

### 6.5 Known Limitations

- **No true CVD outcomes:** All models are trained/evaluated against the rule-based MIMO_SCORE tiers, not actual future cardiovascular events. Validation against longitudinal CVD outcome data is the critical next step.
- **Preeclampsia and gestational hypertension** are not directly available in the current public NHANES extract — these are central clinical concepts represented only through PRAMS aggregates, FinnGen endpoints, and scientific literature.
- **The score is a prototype**, not a validated clinical diagnostic tool. It demonstrates how public data can support risk stratification and identifies which variables shift patients between tiers.

### 6.6 Three-Step Product Roadmap for AI

1. **Step 1 (current):** Home monitoring with MIMO — data collection through the blood pressure device and app.
2. **Step 2 (this repository):** Compute a cardiovascular risk score — turning collected data into actionable insights for healthcare professionals.
3. **Step 3 (future):** Hospital and clinician integration — embedding MIMO data and risk scores into clinical workflows for preventive action.

---

## 7. Repository Structure Summary

```
MIMO_score_cdc_pipeline.py     ← Main pipeline orchestrator
nhanes/pipeline.py             ← NHANES extraction and cleaning
prams/pipeline.py              ← PRAMS extraction and cleaning
finngen/pipeline.py            ← FinnGen endpoint processing
analysis.py                    ← Summary statistics and dashboards
combine_datasources.py         ← Harmonized cross-source long table
prepare_comparison_datasets.py ← Normalized comparison CSVs
logistic_risk_model.py         ← Binary logistic regression model
models/
  ordinal_logistic/model.py    ← Ordinal logistic regression
  gradient_boosting/model.py   ← Calibrated gradient boosting
  explainable_gam/model.py     ← Explainable additive model (best)
  kmeans/model.py              ← Exploratory clustering
  run_all.py                   ← Run all four models
  compare_models.py            ← Model comparison report
```
