For MIMO_SCORE, I would **not use k-means as the main classifier**. K-means is unsupervised, so it can discover patient subgroups, but it does not learn “true” Low / Moderate / High risk unless you already define labels afterward.

My recommended path:

| Rank | Model | Recommendation | Why |
|---:|---|---|---|
| 1 | **Ordinal logistic regression** | Best first supervised model for Low / Moderate / High | Risk tiers are ordered. More interpretable than most ML models. Good for medical explanation. |
| 2 | **Regularized logistic regression** | Best for binary `High` vs `Not High` | Simple, stable, explainable, easy to calibrate. Good current next step. |
| 3 | **Gradient boosting trees**: XGBoost / LightGBM / CatBoost | Best performance candidate | Handles nonlinear relationships between BP, BMI, age, cholesterol, depression, diabetes. Needs calibration and careful validation. |
| 4 | **Explainable Boosting Machine / GAM** | Best balance of interpretability + nonlinear effects | Very good for medical tabular data because feature effects can be shown clearly. |
| 5 | **Random forest** | Useful baseline, not my first deployment choice | Robust but less calibrated and less interpretable than logistic/GAM/boosting. |
| 6 | **Survival models**: Cox, Random Survival Forest, survival gradient boosting | Best future model if you get real CVD outcome dates | Use this when you have time-to-event outcomes like CVD event within 5 years postpartum. |
| 7 | **K-means / Gaussian mixture clustering** | Exploratory only | Good to discover phenotypes, not to assign clinical risk unless externally validated. |
| 8 | **Deep learning MLP / tabular transformer** | Not recommended yet | Your current dataset is tabular and modest size. DL adds complexity without clear benefit unless you later have huge EHR/time-series data. |

My practical recommendation for your project:

1. Keep the **rule-based MIMO_SCORE** as baseline.
2. Add **ordinal logistic regression** for 3-tier risk classification.
3. Keep the current **binary logistic regression** for `High` vs `Not High`.
4. Add **calibrated gradient boosting** as the stronger ML comparison.
5. Use k-means only to explore whether there are natural maternal-risk phenotypes.

For medical risk models, prioritize:
- **Calibration**, not only AUC.
- **External validation** on a separate dataset.
- **Bias/fairness checks** by age, race/ethnicity, pregnancy history, and postpartum status.
- **Interpretability** for clinicians.
- **Clear labeling** that the current target is rule-based risk, not true future CVD events.

This matches clinical prediction-model guidance: TRIPOD+AI emphasizes reporting discrimination, calibration, and clinical utility for regression/ML prediction models; PROBAST+AI focuses on bias and applicability; FDA transparency guidance also stresses understandable model logic, performance, and validation context. Sources: [TRIPOD+AI BMJ](https://www.bmj.com/content/385/bmj.q902), [PROBAST+AI BMJ](https://www.bmj.com/content/388/bmj-2024-082505), [FDA ML transparency guidance](https://www.fda.gov/medical-devices/software-medical-device-samd/transparency-machine-learning-enabled-medical-devices-guiding-principles).

## Implemented Model Suite

The first four recommended model families are now implemented in separate folders:

| Model | Source folder | Output folder | Current result |
|---|---|---|---|
| Ordinal logistic regression | `models/ordinal_logistic/` | `MIMO_score_output/models/ordinal_logistic/` | Accuracy 0.8639, macro F1 0.8610 |
| Calibrated gradient boosting | `models/gradient_boosting/` | `MIMO_score_output/models/gradient_boosting/` | Accuracy 0.7201, macro F1 0.6702 |
| Explainable GAM-like additive model | `models/explainable_gam/` | `MIMO_score_output/models/explainable_gam/` | Accuracy 0.9200, macro F1 0.9143 |
| K-means clustering | `models/kmeans/` | `MIMO_score_output/models/kmeans/` | Accuracy 0.4598 after cluster-to-tier mapping |

Run all models:

```bash
/usr/local/bin/python3 -m models.run_all
```

Shared comparison output:

```text
comparison/model_suite_comparison.csv
```

Current best 3-tier comparison model: **explainable GAM-like additive model**. It has the strongest accuracy and macro F1 while preserving interpretable feature-shape outputs.

Important caveat: these models are evaluated against the current rule-based MIMO_SCORE tiers, not true future cardiovascular events.
