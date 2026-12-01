# AI-use log

## 1. Tool, tier, date
| Tool | Tier | Date | Used for |
|---|---|---|---|
| Claude (Claude Code on claude.ai) | _TODO: your plan, e.g. Pro_ | 2026-12-01 | Repo setup, writing `analysis.py`, README, draft of this log |

## 2. Note on `MY_FORECAST.md`
I wrote the forecast myself, before seeing the data. I typed my answers into the Claude chat; the AI only asked
neutral questions (country; will believing / belonging / practice be higher, lower or the same in 2036, and why)
and saved my text into `MY_FORECAST.md` word for word, without changes or suggestions. It was the first commit.

## 3. Prompts (verbatim)
1. «ні, треба це завдання» + the full text of the assignment email from T. Brik
2. «що тобі треа для цьгго?»
3. «Спершу твій `MY_FORECAST.md` виведи» (Claude refused to write it: it must be my own)
4. «давай я сюди тобі напишу - виведи питання»
5. My forecast answers (now in `MY_FORECAST.md`)
6. «сам створи все на гіт - у тебе є конектор»
7. «створи сам чи це клод код може?»
8. «стоври репозиторій»
9. «є»
10. «є, дав доступ»
11. «все сам» (plus the quoted list of next steps)

_TODO: add every further prompt verbatim._

## 4. What I did with the output, and why
- **Code (`analysis.py`)**: written by Claude, tested on synthetic data first, then run on the real IVS file.
  _TODO: what you checked yourself (variable names vs codebook, recodes, numbers in by_wave.csv)._
- **Method choices** (cohort + period logit, two scenarios, bootstrap range, back-cast on the last wave):
  _TODO: do you agree with them, and why._
- **Scenario text**: _TODO: what you wrote yourself / changed._

## 5. Claim checked against a named source
_TODO after running on real data. Example: compare the "belonging" share for the latest wave with
Statistics Norway (SSB), table "Church of Norway members" (share of population). Write: claim, source, what it says, verdict._
