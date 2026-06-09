"""Run all MIMO_SCORE model comparison scripts."""

from __future__ import annotations

from models.explainable_gam.model import fit_gam_model
from models.gradient_boosting.model import fit_gradient_boosting
from models.kmeans.model import fit_kmeans_model
from models.ordinal_logistic.model import fit_ordinal_model


def main() -> None:
    print("Running ordinal logistic model...")
    ordinal = fit_ordinal_model()
    print(ordinal["metrics"])

    print("\nRunning calibrated gradient boosting model...")
    boosting = fit_gradient_boosting()
    print(boosting["metrics"])

    print("\nRunning explainable GAM-like model...")
    gam = fit_gam_model()
    print(gam["metrics"])

    print("\nRunning k-means clustering model...")
    kmeans = fit_kmeans_model()
    print(kmeans["metrics_after_cluster_to_tier_mapping"])

    print("\nModel suite complete. Comparison saved -> comparison/model_suite_comparison.csv")


if __name__ == "__main__":
    main()
