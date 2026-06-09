# NHANES Risk Score Population Analysis

This report analyzes adult female NHANES respondents with pregnancy history.

## Population

- Rows: 8,703
- Mean risk score: 3.69
- Risk score range: 0 to 9
- Mean systolic BP: 123.8 mmHg
- Mean diastolic BP: 72.28 mmHg
- Mean heart rate: 72.4 bpm
- Mean PHQ-9 score: 3.9
- Complete PHQ-9 rows: 8,610
- PHQ-9 depression >=10 rows: 1,001
- Risk tier changes due to depression point: 353
- Elevated heart rate rows: 120
- Risk tier changes due to heart-rate point: 45
- Score recalculation mismatches: 0

## Risk Tiers

- Low: 2,709 (31.1%)
- Moderate: 4,312 (49.5%)
- High: 1,682 (19.3%)

## Strongest High-Risk Separators

- Diabetes history: high-risk share is 54.7 percentage points higher when present; mean score difference 2.51.
- Current hypertension: high-risk share is 36.6 percentage points higher when present; mean score difference 3.02.
- Obesity: high-risk share is 29.4 percentage points higher when present; mean score difference 1.68.
- PHQ-9 depression >=10: high-risk share is 27.5 percentage points higher when present; mean score difference 1.29.
- Heart rate >100 bpm: high-risk share is 26.9 percentage points higher when present; mean score difference 1.19.

## Generated Images

- `risk_population_overview.png`
- `risk_factor_impact.png`
- `risk_score_composition_by_tier.png`
- `vitals_by_risk_tier.png`
- `risk_marker_correlation_heatmap.png`
- `heart_rate_score_effect.png`
- `depression_score_effect.png`