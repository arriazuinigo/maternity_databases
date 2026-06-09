# RISK SCORE

## Product Inputs To Consider Later

- Google / Apple Health synchronization
- Sleep
- Steps
- Weight
- Height
- Blood pressure monitor readings
- Heart rate / pulse
- Low / average / high systolic blood pressure
- Low / average / high diastolic blood pressure
- Low / average / high heart rate in bpm

## NHANES Risk Score Fix Completed

The NHANES pipeline was corrected so the processed dataset no longer misuses reproductive-history variables.

Corrected mappings:

```text
RHQ131 -> ever pregnant
RHQ162 -> gestational diabetes history
RHQ197 -> months since having baby / postpartum timing proxy only
BPQ050A -> currently taking prescribed high-blood-pressure medication
```

Unavailable from the current public NHANES extract:

```text
preeclampsia history
gestational hypertension history
any HDP history
```

The NHANES score is now a general cardiovascular risk prototype among adult women with pregnancy history. It uses BP, diabetes, gestational diabetes, obesity, cholesterol, and age. It should not be called a validated hypertensive-disorders-of-pregnancy score unless another validated HDP data source is added.

Heart rate / pulse in bpm is now included in the final dataset:

```text
heart_rate_bpm_low
heart_rate_bpm_mean
heart_rate_bpm_high
elevated_heart_rate
phq9_score
phq9_complete
phq9_severity
depression_phq9_moderate
```

It is now scored lightly:

```text
heart_rate_bpm_mean > 100 bpm -> elevated_heart_rate = 1 -> +1 point
```

Systolic and diastolic BP still carry the larger cardiovascular weight through `current_htn` (+2).

NHANES depression screening is now included through DPQ / PHQ-9:

```text
DPQ010-DPQ090 complete -> phq9_score 0-27
phq9_score >= 10 -> depression_phq9_moderate = 1 -> +1 point
```

## Elements To Measure

- **Blood pressure monitor**: Device used to measure blood pressure. The technical word is **sphygmomanometer**.
- **Systolic blood pressure**: The pressure in the arteries when the heart contracts and pumps blood. It is the **top number** in a blood pressure reading.
- **Diastolic blood pressure**: The pressure in the arteries when the heart relaxes between beats. It is the **bottom number** in a blood pressure reading.
- **Heart rate**: The number of times the heart beats per minute.
- **Pulse**: The physical beat you can feel in arteries, usually at the wrist or neck. It is often used similarly to **heart rate**.
- **Beats per minute - bpm**: The unit used to measure heart rate or pulse. Example: **72 bpm** means 72 heartbeats per minute.






# RISK SCORE: 

- Nuestra app 
1. Google / Apple health sincronization:
* Sleep 
* Steps 
* weigth ( as input )
* Heigth 


2. 



I updated [risk_score.md](/Users/arriazui/Downloads/master/maternity_databases/risk_score.md:1) with a full table explaining each risk-score element, the raw NHANES column used, its meaning, the scoring rule, points, and whether it is valid.

Important finding: the current index has a few incorrect reproductive-variable mappings. Specifically:

```text
RHQ197 is months since having baby, not preeclampsia.
RHQ171 is number of deliveries with live birth, not gestational hypertension.
RHQ074 is infertility attempt history, not gestational diabetes.
RHQ031 is regular periods in past 12 months, not ever pregnant.
```

So the current NHANES score is useful as a general CVD prototype using BP, BMI, cholesterol, age, and diabetes, but it should not yet be described as a valid preeclampsia / gestational-hypertension risk score until we fix those mappings.

The doc now includes a recommended corrected configuration:

```text
Use RHQ131 for ever pregnant.
Use RHQ162 for gestational diabetes.
Use RHQ197 only as postpartum timing.
Remove or mark preeclampsia / gestational hypertension as unavailable in NHANES unless another validated source is added.
Use BPQ050A if available for current HBP medication.
```

I verified this against the official NHANES codebooks: [RHQ_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/RHQ_J.htm), [BPQ_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BPQ_J.htm), [BPX_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BPX_J.htm), [TCHOL_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/TCHOL_J.htm), [HDL_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/HDL_J.htm), [DIQ_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DIQ_J.htm), and [BMX_J](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BMX_J.htm).