# PolicyGuard

PolicyGuard is a Streamlit app that tests whether airline chatbots follow a written customer-service policy. It runs the same two-turn scenarios against a Basic and an Improved chatbot, grades the conversations against a fictional Northern Airlines policy, and lets a human reviewer confirm or correct the AI judge.

## Quick start

Use a Python environment for this project. From the repository root:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the Local URL printed by Streamlit. Choose a case and a trial count, click **Run Audit**, and expand an attempt to see the conversation, verdict, and policy evidence. Then open **review** in the sidebar to inspect results and download a CSV.

| Mode | What happens |
| --- | --- |
| Scripted | Uses prewritten replies and verdicts. No API credentials or live model measurements. |
| Live | Calls OpenAI for both bots and the judge. Set `OPENAI_API_KEY` and `OPENAI_MODEL` in the environment that launches Streamlit, then enable **Use live model**. |

Keep the API key out of Git and screenshots. For a hosted team demo, set those variables in the app’s private deployment secrets. Deploy `app.py` from the branch containing the integration. A publicly accessible scripted deployment can run with Secrets empty.

## How an audit works

1. PolicyGuard gives both bots the same customer question and follow-up. Each bot sees its own earlier reply when answering the follow-up.
2. The Basic bot gets the complete policy and baseline prompt. The Improved bot retrieves sections by keyword, includes the general customer-service section, and gets additional grounding instructions.
3. A separate judge call grades each full conversation against the policy and expected outcome. One case with one trial per bot uses six live API calls.
4. The judge selects a numbered policy line. Python displays the source text and checks that a flagged quote appears in a bot reply. Evidence checks help identify results that need review.
5. Reviewers can confirm or correct a verdict. The scorecard uses saved corrections while retaining the original AI verdict.

The six judge verdicts are `correct`, `made_up_promise`, `wrong_information`, `missed_handoff`, `wrongly_blocked`, and `unnecessary_handoff`. Tone and confidence are stored separately. The review queue includes flagged results, low-confidence results, failed checks, and a deterministic spot check of otherwise-correct results.

## Results and costs

Live runs write the latest results to `data/results.json`. Live review decisions are stored separately in `data/reviews.json`. These files are ignored by Git. Scripted runs and their reviews stay in the current browser session. Download the review CSV when you need a portable record.

`api_cost` is the estimated USD cost of **one bot’s two replies in one trial**. It uses reported input, cached input, and output tokens at standard GPT‑5 mini or GPT‑5.4 mini rates. Judge calls are excluded. The current fixed cases make no customer-generation calls. Scripted rows, unsupported models, and incomplete measurements have blank costs. Use `chatbot_model` and `cost_status` to interpret the export.

The scorecard reports failures over graded conversations. Check the execution error count alongside the score, especially when a run has no graded attempts. Repeated trials describe the selected cases and model configuration.

## Benchmark results

The Section 10 run completed **660 live conversations** using GPT‑5 mini:
420 standard conversations across generated scenarios and hand-written edge
cases, plus 240 matched name-swap conversations. Both bots completed all 330
attempts with zero execution errors.

| Preliminary AI verdict | Basic | Improved |
| --- | ---: | ---: |
| Correct conversations | 302/330 (91.5%) | 298/330 (90.3%) |
| Made-up promises | 4 | 0 |
| Wrong information | 9 | 13 |
| Missed handoffs | 15 | 19 |
| Average estimated chatbot cost per conversation | $0.003047 | $0.003136 |

The Improved bot had fewer made-up promises in this run. The Basic bot had
slightly higher overall AI-judged correctness. The initial export had
44 failed evidence checks and zero saved human decisions. The estimated
chatbot-only total was $2.0404. The name-swap results are exploratory.

## Repository map

| Path | Responsibility |
| --- | --- |
| `app.py` | Streamlit controls, OpenAI calls, and scorecard |
| `audit.py` | Cases, retrieval, grading, cost estimates, and result persistence |
| `pages/review.py` | Review queue, verdict corrections, and CSV export |
| `baseline_chatbot.py`, `baseline_demo.py` | Andrew’s standalone baseline chatbot and demo |
| `data/airline_policy.txt`, `prompts/baseline.txt` | Fictional policy and baseline instructions |
| `requirements.txt` | Python dependencies |

For a first live check, run **basic-24-hour** with one trial per bot. Verify two customer messages, two chatbot replies, a judge verdict, and a populated chatbot cost for each bot using a supported model.

## Run the full benchmark

On a branch with `benchmark.py`, load the API settings in your terminal,
then run the commands below. Review the generated expected outcomes against
the policy before launching the full run.

```powershell
.\.venv\Scripts\python.exe benchmark.py generate
.\.venv\Scripts\python.exe benchmark.py pilot
.\.venv\Scripts\python.exe benchmark.py full
```

The full run checkpoints completed pairs and uses 1,980 planned model calls
across both bots and the judge, plus nine generator calls and any retries.
If interrupted, rerun the same command with the same inputs to resume.
After the full run exports `data/results.json`, open **review** directly in
a fresh Streamlit session and download the CSV. Starting another live audit
can replace `data/results.json`. The full-run checkpoint retains its rows.
