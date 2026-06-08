# FinnGen GWAS Summary Stats

This folder tracks FinnGen GWAS summary-stat endpoints relevant to hypertensive disorders of pregnancy:

- `O15_PREECLAMPS` - Pre-eclampsia
- `O15_GESTAT_HYPERT` - Gestational pregnancy-induced hypertension
- `O15_PRE_OR_ECLAMPSIA` - Pre-eclampsia or eclampsia

FinnGen public GWAS results are free to access, but summary-stat download instructions are sent after completing the FinnGen access form. Use the endpoint browser/Risteys links in `heartbloom_output/finngen_endpoint_manifest.csv` to inspect endpoints, then place downloaded `.gz` or `.tsv.gz` files in `finngen/raw/`.

Run:

```bash
/usr/local/bin/python3 -m finngen
```

Outputs:

- `heartbloom_output/finngen_endpoint_manifest.csv`
- `heartbloom_output/finngen_processed.csv`
- `heartbloom_output/finngen_summary.json`

If raw summary-stat files are present, `finngen_processed.csv` stores top/significant variants. If not, it stores endpoint metadata so the datasource can still be recombined with the rest of the project.

References:

- FinnGen access page: https://www.finngen.fi/en/access_results
- FinnGen GWAS format docs: https://docs.finngen.fi/finngen-data-specifics/green-library-data-aggregate-data/core-analysis-results-files/gwas-results-format
- Risteys endpoint `O15_PREECLAMPS`: https://risteys.finngen.fi/endpoints/O15_PREECLAMPS
- Risteys endpoint `O15_GESTAT_HYPERT`: https://risteys.finngen.fi/endpoints/O15_GESTAT_HYPERT
- Risteys endpoint `O15_PRE_OR_ECLAMPSIA`: https://risteys.finngen.fi/endpoints/O15_PRE_OR_ECLAMPSIA
