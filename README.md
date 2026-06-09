# MIMO_SCORE

MIMO_SCORE is a prototype maternal cardiovascular risk score. The goal is to create an extra layer of logic on top of public pregnancy, postpartum, cardiovascular, mental-health, and genetic-risk data.

This repository does not claim that one public database alone contains the full clinical truth for postpartum cardiovascular disease. Instead, it uses each datasource for the part it can support:

- NHANES gives person-level cardiovascular measurements.
- PRAMS gives population-level pregnancy and postpartum surveillance indicators.
- FinnGen gives genetic endpoint context for hypertensive disorders of pregnancy.
- Scientific literature provides the clinical rationale connecting pregnancy complications, postpartum risk, and later cardiovascular disease.

The current implementation writes outputs to `MIMO_score_output/` and keeps the runnable pipeline name as `MIMO_score_cdc_pipeline.py`.

## 1. What MIMO_SCORE Measures

MIMO_SCORE is currently implemented as a rule-based risk index for adult female NHANES respondents with pregnancy history. It combines measurable risk factors that are relevant to future cardiovascular risk:

| Element | Current data source | Meaning in the score |
|---|---|---|
| Current hypertension | NHANES blood pressure and medication fields | Adds risk when systolic BP is >=130, diastolic BP is >=80, or hypertension medication is reported |
| Diabetes history | NHANES diabetes questionnaire | Adds risk for reported diabetes |
| Gestational diabetes history | NHANES reproductive questionnaire | Adds risk for diabetes during pregnancy |
| Obesity | NHANES body measurements | Adds risk when BMI is >=30 |
| Dyslipidemia | NHANES total cholesterol and HDL | Adds risk when total cholesterol is high or HDL is low |
| Depression symptoms | NHANES PHQ-9 / DPQ module | Adds risk when PHQ-9 score is >=10 |
| Heart rate | NHANES pulse measurements | Adds risk when mean heart rate is >100 bpm |
| Age | NHANES demographics | Adds risk for older age groups |

Important limitation: public NHANES, in the modules currently extracted here, does not directly identify preeclampsia or gestational hypertension history at the person level. Those concepts are still scientifically central to the MIMO_SCORE project, but they are represented through PRAMS aggregate indicators, FinnGen endpoints, and literature rather than direct NHANES patient-level flags.

## 2. Datasources

### NHANES

NHANES is the main person-level modeling dataset in this repository. It is used because it contains individual respondent records that can be merged by `SEQN`.

Current extracted NHANES information includes:

- Demographics and age
- Pregnancy history
- Gestational diabetes history
- Blood pressure measurements
- Blood pressure medication questionnaire fields
- Heart rate / pulse
- BMI and waist measurements
- Total cholesterol and HDL cholesterol
- Diabetes history
- PHQ-9 depression symptom fields

Current processed file:

- `MIMO_score_output/nhanes_processed.csv`

Current NHANES modeling population:

- 8,703 adult female respondents with pregnancy history
- 8,610 with complete PHQ-9 scoring
- 248 marked as recent postpartum <=12 months

### PRAMS

PRAMS is used as an aggregate surveillance datasource. It does not provide the same kind of person-level rows as NHANES in this project, so it should not be merged as if it were patient data.

PRAMS is useful for:

- Pregnancy and postpartum population indicators
- State or surveillance-site level prevalence patterns
- Topics such as maternal morbidity, pregnancy history, mental health, tobacco use, and postpartum care
- Context around hypertensive disorders and postpartum maternal health at the population level

Current processed file:

- `MIMO_score_output/prams_processed.csv`

Current PRAMS extract:

- 63,055 cardiovascular, pregnancy, postpartum, mental-health, or related indicator rows

### FinnGen

FinnGen is used for genetic endpoint context, especially hypertensive disorders of pregnancy. It is not currently a person-level clinical dataset in this pipeline.

Current FinnGen endpoints tracked:

- Pre-eclampsia
- Gestational pregnancy-induced hypertension
- Pre-eclampsia or eclampsia

Current processed file:

- `MIMO_score_output/finngen_processed.csv`

Current FinnGen extract:

- 3 endpoint metadata rows
- 0 local variant rows, unless downloaded FinnGen summary-stat files are placed in `finngen/raw/`

## 3. Current Score Distribution

The current MIMO_SCORE prototype was generated on the NHANES person-level dataset.

| Risk tier | Count | Percent |
|---|---:|---:|
| Low | 2,709 | 31.1% |
| Moderate | 4,312 | 49.5% |
| High | 1,682 | 19.3% |

Score summary:

- Rows scored: 8,703
- Score range: 0 to 9
- Mean score: 3.69
- Score recalculation mismatches: 0

Population marker averages:

- Mean systolic BP: 123.8 mmHg
- Mean diastolic BP: 72.28 mmHg
- Mean heart rate: 72.4 bpm
- Mean PHQ-9 score: 3.9

Depression and heart-rate effects:

- PHQ-9 depression >=10 added 1 point for 1,001 respondents.
- Depression changed risk tier for 353 respondents.
- Heart rate >100 bpm added 1 point for 120 respondents.
- Heart rate changed risk tier for 45 respondents.

Generated analysis files:

- `MIMO_score_output/risk_analysis/risk_population_analysis.md`
- `MIMO_score_output/risk_analysis/risk_population_summary.json`
- `MIMO_score_output/risk_analysis/risk_population_overview.png`
- `MIMO_score_output/risk_analysis/risk_factor_impact.png`
- `MIMO_score_output/risk_analysis/risk_score_composition_by_tier.png`
- `MIMO_score_output/risk_analysis/vitals_by_risk_tier.png`
- `MIMO_score_output/risk_analysis/risk_marker_correlation_heatmap.png`
- `MIMO_score_output/risk_analysis/heart_rate_score_effect.png`
- `MIMO_score_output/risk_analysis/depression_score_effect.png`

## Run The Project

Install dependencies:

```bash
/usr/local/bin/python3 -m pip install -r requirements.txt
```

Run the full extraction:

```bash---
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"
```

Regenerate analysis, combined files, comparison files, and images:

```bash
/usr/local/bin/python3 analysis.py
/usr/local/bin/python3 combine_datasources.py
/usr/local/bin/python3 prepare_comparison_datasets.py
/usr/local/bin/python3 my_info/risk_score_population_analysis.py
```

For the detailed run guide, see `my_info/run_guide.md`.

## Interpretation

MIMO_SCORE should be interpreted as an exploratory scoring layer, not a validated clinical diagnostic tool. The current logic is useful for understanding how public data can support risk stratification, which variables move people between risk tiers, and where future clinical datasets would improve the model.

The next scientifically important step is validation against a datasource that contains true longitudinal cardiovascular outcomes or clinically confirmed hypertensive disorders of pregnancy at the patient level.
