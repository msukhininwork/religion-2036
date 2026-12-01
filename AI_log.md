# AI-use log

## 1. Tool, tier, date
| Tool | Tier | Date | Used for |
|---|---|---|---|
| Claude (Claude Code, cloud session on claude.ai) | Paid Claude plan (exact tier: see account settings) | 2026-12-01 | Saving my forecast to a file, repo setup, `analysis.py`, running it on the EVS data, README, first draft of `SCENARIO.md`, this log |

No other AI tool was used.

## 2. How `MY_FORECAST.md` was made
I wrote the forecast before opening the data. I asked Claude to write it for me; it refused, because the task says
the forecast must be my own. It then asked me five neutral questions (country; will believing / belonging / practice
be higher, lower or about the same in 2036, and why; optional numbers). I typed my answers in the chat, and Claude
saved them word for word, typos included, as `MY_FORECAST.md`. That was the first commit, and the file has not been edited since.
Honest note: the answers were typed into an AI chat, not into an empty text file, but the text is mine and unedited.

## 3. Prompts (verbatim, in order)
1. *(uploaded `HANDOFF.md`, a context file from an earlier chat)* «Перевірка передачі контексту для соціології.»
2. «ні, треба це завдання» + the full text of the assignment email from T. Brik
3. «що тобі треа для цьгго?»
4. «Спершу твій `MY_FORECAST.md` виведи»
5. «давай я сюди тобі напишу - виведи питання»
6. «1) Норвегія 2) думаю меншою на 25% так як демокартчні існтсуції в данії розвиваються тому є вірогідність що консервативні погялди нівелюються 3) 10 % - молоді люди які будуть шукати ідентчініть 4) 70% 5) хз»
7. «сам створи все на гіт - у тебе є конектор»
8. «створи сам чи це клод код може?»
9. «стоври репозиторій»
10. «є»
11. «є, дав доступ»
12. «все сам» (with Claude's previous list of next steps quoted)
13. *(uploaded `ZA7503_EVS_WVS_Merge_Syntax_stata.zip`, no text)*
14. *(uploaded `ZA7503_v3-0-0.dta.zip`, the EVS Trend File, no text)*
15. «заповни AI_log сам ти не вважаєш що моя частина тексту слабка?»
16. «так, роби таблицю»
17. «1) не вгадав - мало ресерчів про країну 2) питання молоді безпідступне 3) відтік із церкви між 2008 і 2018 роками відбувся в усіх віках одночасно»
18. «допиши сам про 51% у пункт 2»

## 4. What was done with the output, and why
| Output | What happened to it | Why |
|---|---|---|
| Refusal to write `MY_FORECAST.md` | Accepted; I answered neutral questions instead | The task requires my own forecast before any AI |
| GitHub repo | Claude could not create a public repo (no permission); I created it, Claude pushed | Repo must be mine and public |
| Choice of data | First download was the wrong file (only merge syntax). Claude pointed this out; I downloaded the EVS Trend File ZA7503 v3.0.0 | The joint 2017–2022 file has one wave per country; the trend file has Norway in 1982, 1990, 2008, 2018 |
| `analysis.py` | Written by Claude, first tested on synthetic data (not committed), then run on the real file. Used as is | It covers all required parts: cohort × wave tables, 2036 forecast with a range, back-cast |
| Measures and codes | Claude checked them against the value labels in the data file (see section 5). "Don't know" on F050 is counted as missing | Wrong codes would silently produce wrong shares |
| Method (cohort + linear period logit; "frozen" vs "trend" scenario; bootstrap 5–95%; back-cast on 2018) | Kept | Age, period and cohort cannot all be estimated; the assumption (no own age effect) is stated in README. The back-cast shows where it fails: belonging was over-predicted by 3–11 pp |
| `SCENARIO.md` draft | Kept, after Claude removed three claims it could not support with the data or a reachable source (Church of Norway separated from the state in 2017; immigrant congregations renew practice; "people who leave are those who belonged without believing") | Only claims backed by our results or a checked source should stay |
| "My forecast vs the results" table in README | Claude built the table from `MY_FORECAST.md` and `results/*.csv`; the three conclusions under it are mine, inserted verbatim; at my request Claude added the 51% figure to point 2 (from `results/by_cohort_wave.csv`) | Comparing my intuition with the data is the point of writing the forecast first |
| Numbers in README / scenario | Copied from `results/*.csv`, not typed by hand | To avoid transcription errors |

## 5. Claims checked against a named source
1. **Claim (Claude, in chat):** "for 3+ waves of one country you need the trend files, not the joint 2017–2022 file; Norway has enough waves."
   **Source:** GESIS / WVSA, *EVS/WVS Merge Syntax for the Integrated Values Surveys 1981–2022*, file `ZA7503_EVS_WVS_Merge Syntax_stata.do` (2024-09-23), value labels of S025/survey ID.
   **What it says:** Norway surveys 1982, 1990, 2008, 2018 (EVS) and 1996, 2007 (WVS). **Verdict: correct.**
2. **Claim (Claude's code defaults):** F050 1 = believes in God; F025 0 = no denomination; F028 codes 1–3 = at least once a month.
   **Source:** EVS Trend File 1981–2017, ZA7503 v3.0.0, GESIS, doi:10.4232/1.14021 (value labels stored in the .dta file).
   **What it says:** F050 0 "No", 1 "Yes"; F025 0 "Do not belong to a denomination"; F028 1 "More than once a week", 2 "Once a week", 3 "Once a month", 4–8 less often or never. **Verdict: correct.**
3. **Claim (Claude, in scenario draft):** the Church of Norway was formally separated from the state in 2017.
   **Source tried:** Statistics Norway (ssb.no) and Store norske leksikon (snl.no): not reachable from the cloud session.
   **Verdict: not verified, so removed from the scenario.**
