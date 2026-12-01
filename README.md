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
EVS Trend File 1981–2017 (ZA7503 v3.0.0, doi:10.4232/1.14021), GESIS, free registration. Norway: 1982, 1990, 2008, 2018.
(WVS Norway 1996 and 2007 could be added from the WVS Trend File; not used here.)
The microdata are **not** in this repository (terms of use). Put the file in `data/` and run:

```bash
pip install -r requirements.txt
python analysis.py --data data/ZA7503_v3-0-0.dta --country 578 --label Norway
```

## Results (EVS Trend File ZA7503 v3.0.0, Norway 1982–2018, n = 4,500)

| | 1982 | 1990 | 2008 | 2018 | 2036 range (5–95%) |
|---|---|---|---|---|---|
| Believing | 75.5% | 65.0% | 56.1% | 47.3% | 37–44% |
| Belonging | 95.9% | 90.2% | 79.9% | 64.0% | 37–63% |
| Practice (monthly+) | 15.4% | 12.7% | 12.8% | 11.7% | 10–16% |

Back-cast of 2018 from 1982–2008: believing 47.6–48.6% predicted vs 47.3% observed; belonging 66.9–74.8% vs 64.0% (too high);
practice 11.9–13.2% vs 11.7%. Tables in `results/`, charts in `results/figures/`.

![Trends and forecast](results/figures/fig1_trends_forecast.png)
![Cohorts](results/figures/fig2_cohorts.png)
![Back-cast](results/figures/fig3_backcast.png)

## My forecast vs the results

`MY_FORECAST.md` was written before the data and is left unedited. Here it is next to what the data and the model show.

| | My forecast (verbatim) | Data, 2018 | Model, 2036 (5–95%) | Match? |
|---|---|---|---|---|
| Believing | «меншою на 25%» (because democratic institutions develop and conservative views fade) | 47.3% believe in God (75.5% in 1982) | 37–44%, a fall of 3–10 pp, i.e. 7–22% relative | **Direction right.** Size: 25% relative (to ~35%) is a bit below the range; 25 pp (to ~22%) is far below it. The argument referred to Denmark, not Norway |
| Belonging | «10 %» (young people will look for identity) | 64.0% have a denomination (95.9% in 1982); 51% among those born in the 1990s | 37–63% | **Unclear** what 10% means (level or change). The reasoning is not supported: the youngest cohorts belong *least*, not most |
| Practice | «70%» (no reason given) | 11.7% attend at least monthly (15.4% in 1982) | 10–16% | **Does not match**: as a level 70% is about six times the real share; as a change, the model expects almost no change |

**What I take from this** (my own words, verbatim; the figure in point 2 was added by Claude at my request):

1) не вгадав - мало ресерчів про країну 
2) питання молоді безпідступне: у народжених у 1990-х belonging найнижча (51% у 2018), а не найвища 
3) відтік із церкви між 2008 і 2018 роками відбувся в усіх віках одночасно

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
