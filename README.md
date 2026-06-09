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

## 4. Logistic Regression Comparison Model

The repository also includes a logistic regression comparison model in `logistic_risk_model.py`.

This model predicts the current rule-based `High` MIMO_SCORE tier from extracted NHANES features. It is useful for comparing the hand-built rule score against a learned statistical weighting of the same data layer.

Important limitation: this is not a true future CVD outcome model. The target is the existing rule-based high-risk tier because the public NHANES extract does not include longitudinal CVD events for these respondents.

Current logistic comparison results:

| Metric | Value |
|---|---:|
| Rows | 8,703 |
| Train rows | 6,528 |
| Test rows | 2,175 |
| Feature count | 18 |
| Test AUC | 0.9795 |
| Test accuracy | 0.9375 |
| Test sensitivity | 0.8595 |
| Test specificity | 0.9561 |
| Test F1 | 0.8415 |
| Probability vs rule-score Pearson correlation | 0.7196 |
| Probability vs rule-score Spearman correlation | 0.8942 |

Logistic model outputs:

- `MIMO_score_output/logistic_model/logistic_scored_nhanes.csv`
- `MIMO_score_output/logistic_model/logistic_model_summary.json`
- `MIMO_score_output/logistic_model/logistic_model_coefficients.csv`
- `MIMO_score_output/logistic_model/logistic_model_report.md`
- `comparison/logistic_vs_rule_score_comparison.csv`
- `MIMO_score_output/logistic_model/logistic_roc_curve.png`
- `MIMO_score_output/logistic_model/logistic_calibration_curve.png`
- `MIMO_score_output/logistic_model/logistic_coefficients.png`
- `MIMO_score_output/logistic_model/logistic_probability_by_rule_tier.png`
- `MIMO_score_output/logistic_model/logistic_rule_score_scatter.png`
- `MIMO_score_output/logistic_model/logistic_confusion_matrix.png`
- `MIMO_score_output/logistic_model/logistic_tier_distribution_comparison.png`

## 5. Additional Model Suite

The four recommended model families are implemented under `models/`, each with its own source folder and output folder.

Run all four:

```bash
/usr/local/bin/python3 -m models.run_all
/usr/local/bin/python3 -m models.compare_models
```

Current model-suite comparison:

| Model | Role | Accuracy | Macro F1 | Mean absolute tier error | Output folder |
|---|---|---:|---:|---:|---|
| Ordinal logistic | Direct ordered Low / Moderate / High classifier | 0.8639 | 0.8610 | 0.1361 | `MIMO_score_output/models/ordinal_logistic/` |
| Calibrated gradient boosting | Nonlinear supervised ML benchmark | 0.7201 | 0.6702 | 0.2810 | `MIMO_score_output/models/gradient_boosting/` |
| Explainable GAM-like additive model | Interpretable nonlinear additive model | 0.9200 | 0.9143 | 0.0800 | `MIMO_score_output/models/explainable_gam/` |
| K-means | Exploratory unsupervised risk clustering | 0.4598 | 0.4338 | 0.5619 | `MIMO_score_output/models/kmeans/` |

The comparison table is saved to:

- `comparison/model_suite_comparison.csv`
- `MIMO_score_output/models/model_suite_comparison_report.md`
- `MIMO_score_output/models/model_suite_accuracy.png`
- `MIMO_score_output/models/model_suite_macro_f1.png`
- `MIMO_score_output/models/model_suite_tier_error.png`
- `MIMO_score_output/models/model_suite_brier_score.png`

Current best 3-tier comparison model:

- `explainable_gam`, because it has the highest accuracy and macro F1 while staying interpretable.

Important limitation: all four models are trained or evaluated against the current rule-based MIMO_SCORE tiers. They are not trained on future cardiovascular outcomes.

## Run The Project

Install dependencies:

```bash
/usr/local/bin/python3 -m pip install -r requirements.txt
```

Run the full extraction:

```bash
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"
```

Regenerate analysis, combined files, comparison files, and images:

```bash
/usr/local/bin/python3 analysis.py
/usr/local/bin/python3 combine_datasources.py
/usr/local/bin/python3 prepare_comparison_datasets.py
/usr/local/bin/python3 my_info/risk_score_population_analysis.py
/usr/local/bin/python3 logistic_risk_model.py
/usr/local/bin/python3 -m models.run_all
```

For the detailed run guide, see `my_info/run_guide.md`.

## Interpretation

MIMO_SCORE should be interpreted as an exploratory scoring layer, not a validated clinical diagnostic tool. The current logic is useful for understanding how public data can support risk stratification, which variables move people between risk tiers, and where future clinical datasets would improve the model.

The next scientifically important step is validation against a datasource that contains true longitudinal cardiovascular outcomes or clinically confirmed hypertensive disorders of pregnancy at the patient level.

## Python File Map And Commands

```mermaid
flowchart TD
    A[NHANES public XPT files] --> B[nhanes/pipeline.py]
    C[PRAMS public API and workbooks] --> D[prams/pipeline.py]
    E[FinnGen endpoint metadata and optional summary stats] --> F[finngen/pipeline.py]

    B --> G[MIMO_score_cdc_pipeline.py]
    D --> G
    F --> G

    G --> H[MIMO_score_output/nhanes_processed.csv]
    G --> I[MIMO_score_output/prams_processed.csv]
    G --> J[MIMO_score_output/finngen_processed.csv]
    G --> K[MIMO_score_output/pipeline_summary.json]

    H --> L[analysis.py]
    I --> L
    J --> L
    L --> M[summary JSON and source dashboards]

    H --> N[combine_datasources.py]
    I --> N
    J --> N
    N --> O[MIMO_score_output/MIMO_score_combined_long.csv]

    H --> P[prepare_comparison_datasets.py]
    I --> P
    J --> P
    P --> Q[comparison/all_databases_comparison.csv]

    H --> R[my_info/risk_score_population_analysis.py]
    R --> S[MIMO_score_output/risk_analysis/*.png and *.csv]

    H --> T[logistic_risk_model.py]
    T --> U[MIMO_score_output/logistic_model/*.png and *.csv]
    T --> V[comparison/logistic_vs_rule_score_comparison.csv]

    H --> W[models/run_all.py]
    W --> X[MIMO_score_output/models/ordinal_logistic]
    W --> Y[MIMO_score_output/models/gradient_boosting]
    W --> Z[MIMO_score_output/models/explainable_gam]
    W --> AA[MIMO_score_output/models/kmeans]
    W --> AB[comparison/model_suite_comparison.csv]
```

| Python file | Meaning | Command |
|---|---|---|
| `MIMO_score_cdc_pipeline.py` | Main orchestration script. Runs NHANES, PRAMS, and FinnGen extraction/processing, writes processed outputs, and optionally writes the combined long table. | `/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"` |
| `nhanes/pipeline.py` | NHANES extraction and cleaning logic. Downloads XPT modules, merges by `SEQN`, filters adult female respondents with pregnancy history, derives vitals/risk fields. | Usually called by the main pipeline. Direct run: `/usr/local/bin/python3 -m nhanes --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"` |
| `prams/pipeline.py` | PRAMS extraction and cleaning logic. Fetches aggregate CDC indicators and exports raw workbook sheets when requested. | Usually called by the main pipeline. Direct run: `/usr/local/bin/python3 -m prams` |
| `finngen/pipeline.py` | FinnGen endpoint and optional local GWAS summary-stat processing for preeclampsia and gestational hypertension endpoints. | Usually called by the main pipeline. Direct run: `/usr/local/bin/python3 -m finngen` |
| `analysis.py` | Re-analyzes processed outputs already on disk and regenerates source summaries and basic dashboards. Does not redownload data. | `/usr/local/bin/python3 analysis.py` |
| `combine_datasources.py` | Standardizes processed NHANES, PRAMS, and FinnGen rows into one harmonized long-format table. | `/usr/local/bin/python3 combine_datasources.py` |
| `prepare_comparison_datasets.py` | Creates cleaner source-specific comparison CSVs and one normalized cross-source comparison table. | `/usr/local/bin/python3 prepare_comparison_datasets.py` |
| `my_info/risk_score_population_analysis.py` | Generates detailed MIMO_SCORE population analysis, factor-impact tables, and risk-score images from `nhanes_processed.csv`. | `/usr/local/bin/python3 my_info/risk_score_population_analysis.py` |
| `logistic_risk_model.py` | Trains a logistic regression comparison model that predicts the current rule-based `High` tier from NHANES features, then writes metrics, coefficients, scored rows, comparison CSVs, and model images. | `/usr/local/bin/python3 logistic_risk_model.py` |
| `models/ordinal_logistic/model.py` | Trains the ordered Low / Moderate / High classifier. | `/usr/local/bin/python3 -m models.ordinal_logistic.model` |
| `models/gradient_boosting/model.py` | Trains a calibrated multiclass boosting benchmark. | `/usr/local/bin/python3 -m models.gradient_boosting.model` |
| `models/explainable_gam/model.py` | Trains an interpretable nonlinear additive model. | `/usr/local/bin/python3 -m models.explainable_gam.model` |
| `models/kmeans/model.py` | Runs exploratory k-means clustering and maps clusters to risk tiers after fitting. | `/usr/local/bin/python3 -m models.kmeans.model` |
| `models/run_all.py` | Runs the four-model suite and refreshes `comparison/model_suite_comparison.csv`. | `/usr/local/bin/python3 -m models.run_all` |
| `models/compare_models.py` | Generates the model-suite comparison report and charts. | `/usr/local/bin/python3 -m models.compare_models` |
| `nhanes/__main__.py`, `prams/__main__.py`, `finngen/__main__.py` | Small command-line wrappers that let each datasource folder run with `python -m`. | See the direct run commands above. |
| `__init__.py` files | Package export files so the datasource folders can be imported by the main pipeline. | Not executed directly. |

Recommended execution order:

```bash
/usr/local/bin/python3 -m pip install -r requirements.txt
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"
/usr/local/bin/python3 analysis.py
/usr/local/bin/python3 combine_datasources.py
/usr/local/bin/python3 prepare_comparison_datasets.py
/usr/local/bin/python3 my_info/risk_score_population_analysis.py
/usr/local/bin/python3 logistic_risk_model.py
/usr/local/bin/python3 -m models.run_all
/usr/local/bin/python3 -m models.compare_models
```
