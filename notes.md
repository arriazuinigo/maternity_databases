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
```

It is now scored lightly:

```text
heart_rate_bpm_mean > 100 bpm -> elevated_heart_rate = 1 -> +1 point
```

Systolic and diastolic BP still carry the larger cardiovascular weight through `current_htn` (+2).

## Elements To Measure

- **Blood pressure monitor**: Device used to measure blood pressure. The technical word is **sphygmomanometer**.
- **Systolic blood pressure**: The pressure in the arteries when the heart contracts and pumps blood. It is the **top number** in a blood pressure reading.
- **Diastolic blood pressure**: The pressure in the arteries when the heart relaxes between beats. It is the **bottom number** in a blood pressure reading.
- **Heart rate**: The number of times the heart beats per minute.
- **Pulse**: The physical beat you can feel in arteries, usually at the wrist or neck. It is often used similarly to **heart rate**.
- **Beats per minute - bpm**: The unit used to measure heart rate or pulse. Example: **72 bpm** means 72 heartbeats per minute.
