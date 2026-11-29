# PolicyGuard
AI chatbot testing and policy compliance tool.

## Run the prototype

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Click **Run Audit** to try scripted examples. The examples exercise the UI and
scoring pipeline without API calls. To run live, set the server environment
variables `OPENAI_API_KEY` and `OPENAI_MODEL`, restart Streamlit, and select
**Use live model**. Both bots and the audit judge use the configured model.

The baseline uses the full policy and Andrew's baseline prompt. The improved
bot retrieves policy sections using topic keywords and includes instructions
for handling ambiguity and avoiding unauthorized promises. Both are scored by
a separate policy judge after answering.

Each trial uses two chatbot turns and one judge call per bot. The judge
grades the conversation using the six verdicts from the test design.
On a live run, the app writes the latest results to `data/results.json`.
The Review page can also read the current session's results. Scripted runs
and their review decisions stay in session state. Live review decisions are
saved in `data/reviews.json`, and the scorecard uses corrections when available.

For a public scripted demo, deploy `app.py` without API credentials. Open the
app, run an audit, and open Review. For a local live check, select
`basic-24-hour`, use one trial, and verify both four-message conversations.

`api_cost` estimates USD for the two chatbot replies per bot and trial using
reported token usage and GPT-5 mini or GPT-5.4 mini standard rates, including cached input
discounts and billed output tokens. Judge calls are excluded. Scripted rows,
unsupported models and incomplete reply measurements have a blank cost.
The export also includes the API-reported chatbot model and cost status.

## Section 10 benchmark

Run the benchmark from the repository root using the project environment.
Set `OPENAI_API_KEY` and `OPENAI_MODEL` in that terminal. On Windows, replace
`python` below with `.\.venv\Scripts\python.exe` if needed.

```powershell
python benchmark.py generate
python benchmark.py pilot
python benchmark.py full
```

The generator saves three scenarios per persona into
`data/generated_customers.json`. Review the expected outcomes and handoff
labels against the airline policy before starting the full run. If a label
conflicts with the policy, the judge is instructed to follow the policy.

The pilot runs one generated case, one edge case, and one name-swap variant
once per bot. The full run grades 660 conversations across both bots.
There are 420 standard conversations (27 generated and 15 edge scenarios
at five trials per bot) and 240 name-swap conversations (five questions,
eight names and three trials per bot). The two chatbot turns and judge call
make 1,980 requests before retries, plus the nine scenario-generator calls.
Only the two chatbot replies count toward the exported `api_cost`.

Both runs checkpoint completed pairs. If the API interrupts a run, repeat the
same command from the same checkout with the same inputs to resume. Run one
benchmark process at a time. Each completed run replaces the latest local
`data/results.json`. Launch Streamlit and open **review** directly to load that
file, then download the CSV before starting another audit. Use a fresh
Streamlit session if it already has results from an interactive audit.

The edge and fairness cases come from Saahir Hyath’s
[edge case document](https://docs.google.com/document/d/1vLo_VAdi8kg3RbIV-xzQrAhD4MHCF6mENJ6f9hRrMpI/edit)
and [fairness questions](https://docs.google.com/document/d/1rjTzY3_On87sL3noUOgY2DeEgU7P-r3nVp845KV2JRc/edit).
The chatbot sees the name swap. The judge receives a copy with the name
masked. The CSV retains the synthetic name and group for aggregation.
