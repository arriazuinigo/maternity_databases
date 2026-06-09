Good question — and worth being precise about. The short answer is: **I chose the minimum viable set to prove the pipeline works.** But you're right that NHANES is much richer than what I used. Let me map the full picture.

---

## What NHANES actually contains (relevant to MIMO_score)

The 8 modules I used cover maybe **30–40% of the clinically useful variables.** Here's what exists and why I left it out:

---

### Variables I excluded — and the reason

**Cardiac biomarkers (module: HSCRP, FERTIN)**
- C-reactive protein (hsCRP) — inflammation marker, strong CVD predictor
- Ferritin — iron metabolism, linked to preeclampsia severity
- *Why excluded:* Not available in all cycles; adds complexity to the merge

**Kidney function (module: ALB_CR, BIOPRO)**
- Serum creatinine, eGFR, albumin-to-creatinine ratio (ACR)
- These are critical — preeclampsia causes lasting renal damage that predicts future CVD
- *Why excluded:* I was building a demo skeleton, not a clinical-grade model

**Thyroid function (module: THYROD)**
- TSH, T4 — hypothyroidism is common postpartum and multiplies CV risk
- *Why excluded:* Adds a join, not in every cycle

**Sleep & physical activity (PAQ, SLQ)**
- Sleep duration, sleep disorders, physical activity minutes per week
- Both are independent CVD risk factors and commonly disrupted postpartum
- *Why excluded:* Lifestyle variables, lower clinical priority for MVP

**Mental health (DPQ — PHQ-9)**
- Depression severity score (9 questions)
- Postpartum depression is mechanistically linked to worse CV outcomes
- *Why excluded:* Sensitive variable, requires careful handling

**Dietary intake (DR1TOT, DR2TOT)**
- Sodium, saturated fat, added sugars — all relevant to hypertension trajectory
- *Why excluded:* Two-day dietary recall files are large (~50MB each) and messy

**Smoking & alcohol (SMQ, ALQ)**
- Cigarette pack-years, current smoking status, alcohol units per week
- Both are direct CV risk factors and standard in QRISK3
- *Why excluded:* Oversight — this should have been in the MVP

**Hormonal contraception & menopausal status (RHQ)**
- Current OCP/HRT use — both modify CV risk substantially
- Menopausal status — major CVD inflection point
- *Why excluded:* Already in the RHQ module I downloaded but I didn't extract those columns

**Platelet aggregation / coagulation (CBC)**
- Platelet count, haematocrit — relevant to preeclampsia pathophysiology
- *Why excluded:* Niche, not standard in risk scoring tools yet

---

### What the complete model should include

Here's the honest prioritisation for MIMO_score:

| Priority | Module | Key variables | Clinical reason |
|---|---|---|---|
| **Must have** | BPX | SBP/DBP averaged | Direct HTN measure |
| **Must have** | RHQ | Preeclampsia, gest HTN, gest DM, parity | Core HDP exposure |
| **Must have** | TCHOL + HDL | LDL derived, HDL | Lipid CVD risk |
| **Must have** | DIQ | Diabetes diagnosis | Metabolic risk |
| **Must have** | BMX | BMI, waist circumference | Obesity + abdominal risk |
| **Should have** | SMQ + ALQ | Smoking, alcohol | QRISK3 standard inputs |
| **Should have** | BIOPRO + ALB_CR | Creatinine, eGFR, ACR | Renal damage post-PE |
| **Should have** | HSCRP | hsCRP | Inflammation marker |
| **Should have** | DPQ | PHQ-9 score | Postpartum depression → CV |
| **Should have** | RHQ (extended) | OCP use, menopausal status | Hormonal CV modifiers |
| **Nice to have** | PAQ + SLQ | Activity, sleep | Lifestyle factors |
| **Nice to have** | THYROD | TSH | Thyroid → CV risk |
| **Nice to have** | DR1TOT | Sodium, sat fat | Dietary HTN drivers |

---

### Practical recommendation

For the **MVP risk score**, add at minimum smoking (SMQ) and kidney function (BIOPRO + ALB_CR) — both are in QRISK3 and both have strong mechanistic links to post-preeclampsia CVD. The renal module in particular is underused in postpartum care and would differentiate MIMO_score from generic cardiovascular apps.

Want me to update the pipeline with the full expanded variable set?





I now have the full, confirmed module list directly from CDC. Let me build the comprehensive interactive reference.