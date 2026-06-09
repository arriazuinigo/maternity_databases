# Logistic Risk Model Comparison

This model predicts the current rule-based `High` MIMO_SCORE tier from NHANES features.
It is a comparison model, not a validated future CVD outcome model.

## Test Metrics

- tp: 361
- tn: 1678
- fp: 77
- fn: 59
- accuracy: 0.9375
- precision: 0.8242
- sensitivity: 0.8595
- specificity: 0.9561
- f1: 0.8415
- brier_score: 0.0445
- auc: 0.9795
- pearson_probability_vs_rule_score: 0.7196
- spearman_probability_vs_rule_score: 0.8942

## Strongest Standardized Coefficients

- Obesity: coefficient 1.968719, OR per SD 7.1615
- Dyslipidemia: coefficient 1.629935, OR per SD 5.1035
- Age: coefficient 1.324795, OR per SD 3.7614
- Diabetes history: coefficient 1.245077, OR per SD 3.4732
- Current HBP medication: coefficient 1.059802, OR per SD 2.8858
- PHQ-9 depression >=10: coefficient 0.951896, OR per SD 2.5906
- Gestational diabetes history: coefficient 0.668089, OR per SD 1.9505
- Systolic BP: coefficient 0.608123, OR per SD 1.837

## Rule Tier vs Logistic Tier

```text
logistic_tier   Low  Moderate  High
rule_tier                          
Low            2244       465     0
Moderate        459      3562   291
High              0       273  1409
```

## Generated Images

- `logistic_roc_curve.png`
- `logistic_calibration_curve.png`
- `logistic_coefficients.png`
- `logistic_probability_by_rule_tier.png`
- `logistic_rule_score_scatter.png`
- `logistic_confusion_matrix.png`
- `logistic_tier_distribution_comparison.png`