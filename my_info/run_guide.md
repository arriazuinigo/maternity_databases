# MIMO_SCORE Run Guide

This guide uses the system Python directly, with no virtual environment.

## 0. Install Dependencies

Run once from the project root:

```bash
/usr/local/bin/python3 -m pip install -r requirements.txt
```

The required packages are `pandas`, `numpy`, `requests`, `pyreadstat`, `matplotlib`, and `openpyxl`.

## 1. Extraction

### Full Processed Extraction

This downloads and processes all configured NHANES cycles, PRAMS aggregate indicators, and FinnGen endpoint metadata:

```bash
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"
```

Main outputs:

- `MIMO_score_output/nhanes_processed.csv`
- `MIMO_score_output/nhanes_high_risk.csv`
- `MIMO_score_output/prams_processed.csv`
- `MIMO_score_output/finngen_endpoint_manifest.csv`
- `MIMO_score_output/finngen_processed.csv`
- `MIMO_score_output/pipeline_summary.json`
- `MIMO_score_output/MIMO_score_combined_long.csv`

### Raw CSV Extraction

This saves raw source files into each datasource folder:

```bash
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --export-raw --raw-only
```

Raw output folders:

- `nhanes/raw/`
- `prams/raw/`
- `finngen/raw/`

Notes:

- NHANES has available public modules for 2015-2016, 2017-2018, 2017-March 2020, and 2021-2023.
- PRAMS raw workbook exports are currently available from selected public MCH indicator workbooks.
- FinnGen is release-based, not annual. The pipeline saves endpoint/access metadata and will also parse local `.gz`, `.tsv.gz`, `.tsv`, or `.csv` summary-stat files placed in `finngen/raw/`.

### Source-Specific Extraction

NHANES only:

```bash
/usr/local/bin/python3 -m nhanes --cycles "2015-2016" "2017-2018" "2017-March 2020" "2021-2023"
```

PRAMS only:

```bash
/usr/local/bin/python3 -m prams
```

FinnGen only:

```bash
/usr/local/bin/python3 -m finngen
```

### Fast Development Check

Use this when you only want to verify that the pipeline works:

```bash
/usr/local/bin/python3 MIMO_score_cdc_pipeline.py --source both --cycles "2017-2018" --prams-max-rows 5000 --no-plots
```

## 2. Analysis And Image Generation

These steps can be run after extraction. They are separated so you can regenerate analysis and images without downloading data again.

### Rebuild Summary And Source Dashboards

```bash
/usr/local/bin/python3 analysis.py
```

Creates or refreshes:

- `MIMO_score_output/pipeline_summary.json`
- `MIMO_score_output/nhanes_dashboard.png`
- `MIMO_score_output/prams_trend.png`

### Rebuild Combined Long Table

```bash
/usr/local/bin/python3 combine_datasources.py
```

Creates or refreshes:

- `MIMO_score_output/MIMO_score_combined_long.csv`
- `MIMO_score_output/combined_datasource_summary.json`

### Rebuild Comparison CSVs

```bash
/usr/local/bin/python3 prepare_comparison_datasets.py
```

Creates or refreshes:

- `comparison/nhanes_comparison.csv`
- `comparison/prams_comparison.csv`
- `comparison/finngen_comparison.csv`
- `comparison/all_databases_comparison.csv`
- `comparison/comparison_summary.json`

### Rebuild Detailed Risk-Score Images

```bash
/usr/local/bin/python3 my_info/risk_score_population_analysis.py
```

Creates or refreshes:

- `MIMO_score_output/risk_analysis/risk_population_summary.json`
- `MIMO_score_output/risk_analysis/risk_population_analysis.md`
- `MIMO_score_output/risk_analysis/risk_factor_impact.csv`
- `MIMO_score_output/risk_analysis/risk_population_overview.png`
- `MIMO_score_output/risk_analysis/risk_factor_impact.png`
- `MIMO_score_output/risk_analysis/risk_score_composition_by_tier.png`
- `MIMO_score_output/risk_analysis/vitals_by_risk_tier.png`
- `MIMO_score_output/risk_analysis/risk_marker_correlation_heatmap.png`
- `MIMO_score_output/risk_analysis/heart_rate_score_effect.png`
- `MIMO_score_output/risk_analysis/depression_score_effect.png`

### Rebuild Logistic Regression Comparison

```bash
/usr/local/bin/python3 logistic_risk_model.py
```

Creates or refreshes:

- `MIMO_score_output/logistic_model/logistic_scored_nhanes.csv`
- `MIMO_score_output/logistic_model/logistic_model_summary.json`
- `MIMO_score_output/logistic_model/logistic_model_coefficients.csv`
- `MIMO_score_output/logistic_model/logistic_model_report.md`
- `MIMO_score_output/logistic_model/logistic_roc_curve.png`
- `MIMO_score_output/logistic_model/logistic_calibration_curve.png`
- `MIMO_score_output/logistic_model/logistic_coefficients.png`
- `MIMO_score_output/logistic_model/logistic_probability_by_rule_tier.png`
- `MIMO_score_output/logistic_model/logistic_rule_score_scatter.png`
- `MIMO_score_output/logistic_model/logistic_confusion_matrix.png`
- `MIMO_score_output/logistic_model/logistic_tier_distribution_comparison.png`
- `comparison/logistic_vs_rule_score_comparison.csv`

The logistic model predicts the current rule-based `High` MIMO_SCORE tier. It is a comparison model, not a validated future CVD outcome model.

### Rebuild Four-Model Suite

```bash
/usr/local/bin/python3 -m models.run_all
/usr/local/bin/python3 -m models.compare_models
```

Creates or refreshes:

- `MIMO_score_output/models/ordinal_logistic/`
- `MIMO_score_output/models/gradient_boosting/`
- `MIMO_score_output/models/explainable_gam/`
- `MIMO_score_output/models/kmeans/`
- `comparison/model_suite_comparison.csv`
- `MIMO_score_output/models/model_suite_comparison_report.md`
- `MIMO_score_output/models/model_suite_accuracy.png`
- `MIMO_score_output/models/model_suite_macro_f1.png`
- `MIMO_score_output/models/model_suite_tier_error.png`
- `MIMO_score_output/models/model_suite_brier_score.png`

Run individual models:

```bash
/usr/local/bin/python3 -m models.ordinal_logistic.model
/usr/local/bin/python3 -m models.gradient_boosting.model
/usr/local/bin/python3 -m models.explainable_gam.model
/usr/local/bin/python3 -m models.kmeans.model
```

These models compare against the current rule-based Low / Moderate / High MIMO_SCORE tiers. They are not trained on future cardiovascular events.

## Recommended Full Workflow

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
