# Religion in Norway, 2036

Homework "Religion in Europe, 2036" (Sociology, KSE). Country: **Norway** (EVS/WVS code 578).

Question: what will religion in Norway look like in 2036: who will **believe**, who will **belong**, and who will **practise**?

| File | What it is |
|---|---|
| `MY_FORECAST.md` | My own forecast, written and committed first, not edited afterwards |
| `analysis.py` | The whole system: descriptives, model, 2036 forecast with range, back-cast |
| `results/` | Tables (CSV) and charts (PNG) produced by `analysis.py` |
| `SCENARIO.md` | One-page scenario for a general reader |
| `AI_log.md` | AI-use log |

## Data
Integrated Values Surveys 1981–2022 (EVS Trend File + WVS Trend File), from GESIS / WVSA after free registration.
The microdata are **not** in this repository (terms of use). Put the file in `data/` and run:

```bash
pip install -r requirements.txt
python analysis.py --data data/<file>.dta --country 578 --label Norway
```

## Measures (IVS variable names; recodes can be changed with flags)
- **Believing**: `F050` "Believe in God", yes = 1.
- **Belonging**: `F025` religious denomination, 0 "no denomination" = 0, any denomination = 1.
- **Practice**: `F028` attendance at religious services, at least once a month (codes 1–3) = 1.
- Birth year `X002` (or survey year minus age `X003`), survey year `S020`, study `S001` (EVS/WVS), weight `S017`.

## Method
1. **Descriptives** by survey and by 10-year birth cohort × survey (`by_wave.csv`, `by_cohort_wave.csv`, Fig. 2).
2. **Model**: for each dimension, a weighted logit with birth-cohort dummies plus a linear period trend.
   Age, period and cohort are collinear (age = year − birth year), so not all three can be estimated;
   the model assumes religiosity is mainly a generational trait plus a common period drift, with no separate age effect.
3. **2036 forecast**: the adult population of 2036 = birth-year mix of the latest survey, aged forward with a rough
   Gompertz survival curve, plus new adults (born after the youngest respondents), who get the youngest cohort's level.
   Two scenarios: **frozen** (only generational replacement) and **trend** (the period drift continues).
   The **range** is the 5th–95th percentile of bootstrap draws from both scenarios.
4. **Back-cast**: fit on all surveys except the latest one, predict the latest survey, compare with what was observed (`backcast.csv`, Fig. 3).

## Limitations
- No age effect: if people become more religious as they age, the forecast is too low for practice.
- Migration is ignored (new adults of 2036 are assumed to resemble today's youngest cohort).
- Survival curve is a rough Gompertz approximation, not Statistics Norway life tables.
- EVS and WVS question wording and sampling differ slightly between waves.
