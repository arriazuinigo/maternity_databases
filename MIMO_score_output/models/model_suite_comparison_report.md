# MIMO_SCORE Model Suite Comparison

These models are evaluated against the current rule-based Low / Moderate / High MIMO_SCORE tiers.
They are not trained on future cardiovascular outcomes.

## Winner Summary

- Best accuracy: Explainable GAM-like (0.9200)
- Best macro F1: Explainable GAM-like (0.9143)
- Lowest mean absolute tier error: Explainable GAM-like (0.0800)

## Model Comparison Table

| Model | Accuracy | Macro F1 | Mean absolute tier error | Multiclass Brier score | Role |
|---|---:|---:|---:|---:|---|
| Explainable GAM-like | 0.9200 | 0.9143 | 0.0800 | 0.1318 | Interpretable nonlinear additive classifier |
| Ordinal logistic | 0.8639 | 0.8610 | 0.1361 | 0.1918 | Ordered 3-tier supervised classifier |
| Calibrated gradient boosting | 0.7201 | 0.6702 | 0.2810 | 0.3908 | Nonlinear supervised benchmark |
| K-means | 0.4598 | 0.4338 | 0.5619 |  | Exploratory unsupervised clustering |

## Interpretation

- The explainable GAM-like model is currently the strongest 3-tier comparison model.
- Ordinal logistic is the best simpler model because it respects the Low < Moderate < High order.
- Gradient boosting underperformed in this lightweight implementation and should be revisited with XGBoost/LightGBM if those dependencies are allowed.
- K-means is useful for exploratory phenotype discovery but should not be the main clinical risk classifier.

## Generated Charts

- `model_suite_accuracy.png`
- `model_suite_macro_f1.png`
- `model_suite_tier_error.png`
- `model_suite_brier_score.png`