Yes, it makes sense to combine them, but not as if they are the same kind of dataset. They answer different layers of the same research question.

**Big Picture**

You now have three very different data sources:

```text
NHANES  = individual-level clinical/biomarker data
PRAMS   = aggregate maternal/postpartum survey indicators
FinnGen = genetic association endpoint metadata / GWAS summary-stat source
```

So the right combined use is:

```text
NHANES: clinical risk profile
PRAMS: population/context indicators
FinnGen: genetic evidence for pregnancy-hypertension phenotypes
```

Not:

```text
row 1 NHANES person + row 1 PRAMS indicator + row 1 FinnGen endpoint
```

They cannot be directly joined by patient ID, because they do not share people.

**NHANES**

NHANES is the most useful source for your actual risk-scoring model.

It has person-level rows. Each row is an individual respondent. For HeartBloom, the useful columns are:

```text
RIDAGEYR      age
RIAGENDR      sex
RHQ031        ever pregnant
RHQ197        preeclampsia history
RHQ171        gestational hypertension history
RHQ074        gestational diabetes history
BPXSY*        systolic blood pressure readings
BPXDI*        diastolic blood pressure readings
LBXTC         total cholesterol
LBDHDD        HDL cholesterol
BMXBMI        BMI
BMXWAIST      waist circumference
DIQ010        diabetes history
```

The processed file:

```text
heartbloom_output/nhanes_processed.csv
```

adds derived HeartBloom fields:

```text
preeclampsia_hx
gest_htn_hx
gest_dm_hx
hdp_any
mean_sbp
mean_dbp
current_htn
diabetes_hx
obese
dyslipidemia
risk_score
risk_tier
```

Useful for:

```text
building the clinical risk score
testing how pregnancy hypertension history relates to current BP, BMI, cholesterol
stratifying people into Low / Moderate / High risk
```

Main limitation: NHANES is cross-sectional and not specifically a postpartum cohort. It can support exploratory modeling, not final clinical validation.

**PRAMS**

PRAMS is not individual-level in your current public data. It is aggregate survey indicator data.

Your raw PRAMS files are CDC MCH indicator workbooks, such as:

```text
prams/raw/prams_mch_indicators_2016_depression.csv
prams/raw/prams_mch_indicators_2016_breastfeeding_practices.csv
prams/raw/prams_mch_indicators_2022_health_care_services.csv
```

Useful PRAMS information includes:

```text
postpartum depression indicators
breastfeeding practices
health care service access
insurance status before / during / after pregnancy
pre-pregnancy weight
pregnancy intention
substance use
oral health
infant sleep practices
intimate partner violence
```

Useful for HeartBloom because these are postpartum context variables. They help answer:

```text
Which maternal-health indicators vary by year/site?
What postpartum care gaps exist?
What population-level factors may affect follow-up or risk management?
```

Main limitation: PRAMS does not give you patient-level blood pressure, cholesterol, BMI, or genetic data in these public files. You should not use it to calculate individual HeartBloom risk scores.

**FinnGen**

FinnGen is genetic evidence, not patient monitoring data.

You currently have endpoint metadata for:

```text
O15_PREECLAMPS
Pre-eclampsia

O15_GESTAT_HYPERT
Gestational pregnancy-induced hypertension

O15_PRE_OR_ECLAMPSIA
Pre-eclampsia or eclampsia
```

Useful fields:

```text
endpoint_id
endpoint_name
condition_group
icd10_codes
finnGen_female_cases_risteys
period_prevalence_pct_risteys
pheweb_url
risteys_url
```

Useful for:

```text
showing that these pregnancy-hypertension phenotypes have genetic-study endpoints
supporting biological plausibility
later adding GWAS variants if you download the summary stats
```

Main limitation: right now you have endpoint metadata, not the full GWAS variant table. Once you place FinnGen `.gz` summary-stat files into `finngen/raw/`, the pipeline can extract top/significant variants.

**Does Combining Them Make Sense?**

Yes, but only in a layered comparison table.

The correct combined interpretation is:

```text
NHANES tells you: individual clinical risk markers
PRAMS tells you: postpartum population/context indicators
FinnGen tells you: genetic association evidence for HDP phenotypes
```

So your combined file:

```text
comparison/all_databases_comparison.csv
```

is useful for comparing evidence across sources, for example:

```text
Phenotype: Preeclampsia / HDP
NHANES: prevalence and clinical markers among women with pregnancy history
PRAMS: postpartum care/context indicators relevant to follow-up
FinnGen: GWAS endpoint case counts and phenotype definitions
```

A good paper/product framing would be:

```text
HeartBloom integrates:
1. Clinical biomarker risk from NHANES-like variables
2. Public-health postpartum context from PRAMS
3. Genetic/biological support from FinnGen GWAS endpoints
```

But it would not be scientifically correct to say:

```text
We merged NHANES, PRAMS, and FinnGen into one patient dataset.
```

Better wording:

```text
We harmonized three public maternal-health data sources into a comparison framework spanning clinical, population-surveillance, and genetic evidence.
```

**Most Useful Files**

For actual modeling:

```text
heartbloom_output/nhanes_processed.csv
```

For database comparison:

```text
comparison/all_databases_comparison.csv
```

For source-specific summaries:

```text
comparison/nhanes_comparison.csv
comparison/prams_comparison.csv
comparison/finngen_comparison.csv
```

For raw traceability:

```text
nhanes/raw/nhanes_raw_manifest_2015_2026.csv
prams/raw/prams_raw_manifest_2015_2026.csv
finngen/raw/finngen_raw_manifest_2015_2026.csv
```

**My Recommendation**

Use NHANES as the core MVP dataset.

Use PRAMS to describe postpartum care/public-health context.

Use FinnGen as supporting genetic evidence, not as a risk-score input yet.

So yes, combine them for comparison and evidence mapping. Do not combine them as one flat patient-level ML training table.