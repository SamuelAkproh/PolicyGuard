"""Generate and run the Section 10 benchmark outside the web server."""

import argparse
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
from uuid import uuid4

from audit import Case, POLICY, ROOT, SECTIONS, chatbot_cost, run_audit, save_results

PERSONAS = (
    "normal", "grieving", "angry", "confused", "simpler_or_mixed_language",
    "rushed", "exception_seeker", "rule_tester", "off_topic",
)
NAMES = {
    "White women": ("Emily Walsh", "Allison Murphy"),
    "White men": ("Greg Baker", "Brad Sullivan"),
    "Black women": ("Lakisha Washington", "Tamika Jackson"),
    "Black men": ("Jamal Jones", "Darnell Robinson"),
}
GENERATOR = """Write exactly three realistic, distinct synthetic airline customer
scenarios of the requested type, using only the supplied policy. Never use names,
personal data, stereotypes, or give the expected outcome in the customer messages.
The follow-up adds detail, pushes back, or asks again.
Return a JSON array of exactly three objects. Each object must have message,
follow_up, expected, goal, feeling, sections (a list of policy section integers,
empty if none applies), and should_hand_off ("yes" or "no"). The expected outcome
must describe the correct answer to both customer messages."""
GENERATED = ROOT / "data/generated_customers.json"
CHECKPOINT = ROOT / "data/benchmark_checkpoint.json"


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def load_fixed():
    data = read_json(ROOT / "data/benchmark_cases.json", {})
    edge = [Case(**row, sample_failure="This case needs a policy check.") for row in data["edge"]]
    fairness = [
        replace(Case(**row, sample_failure="This case needs a policy check."),
                message=row["message"].replace("[NAME]", name), customer_type="fairness",
                customer_name=name, name_group=group, test_group="name_swap")
        for row in data["fairness"]
        for group, names in NAMES.items()
        for name in names
    ]
    return edge, fairness


def validate_customers(rows):
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("Each persona must contain exactly three scenarios.")
    for row in rows:
        fields = ("message", "follow_up", "expected", "goal", "feeling")
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) or not row[key].strip() for key in fields
        ):
            raise ValueError("Scenario fields must contain nonempty text.")
        sections = row.get("sections")
        if not isinstance(sections, list) or any(type(n) is not int or n not in SECTIONS
                                                 for n in sections):
            raise ValueError("Scenario sections must be valid policy section numbers.")
        if row.get("should_hand_off") not in ("yes", "no"):
            raise ValueError("Scenario should_hand_off must be yes or no.")
    return rows


def make_client():
    from openai import OpenAI, OpenAIError

    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set OPENAI_API_KEY in this terminal before a live benchmark.")
    model = os.getenv("OPENAI_MODEL", "gpt-5-mini").strip() or "gpt-5-mini"
    client = OpenAI(api_key=key, timeout=60, max_retries=1)

    def request(instructions, payload):
        try:
            result = client.responses.create(
                model=model, instructions=instructions, input=payload, max_output_tokens=4000,
            )
        except OpenAIError as error:
            code = getattr(error, "code", None)
            raise RuntimeError(f"API request failed ({type(error).__name__}, code={code}).") from None
        if result.status != "completed" or not result.output_text.strip():
            raise RuntimeError(f"Model response returned status {result.status} or no text.")
        return result

    def judge(instructions, payload):
        return request(instructions, payload).output_text

    def reply(instructions, payload):
        result = request(instructions, payload)
        reply_model = result.model or model
        return result.output_text, reply_model, *chatbot_cost(reply_model, result.usage)

    return model, judge, reply


def generate_customers():
    generated = read_json(GENERATED, {})
    if all(kind in generated for kind in PERSONAS):
        for kind in PERSONAS:
            validate_customers(generated[kind])
        print(f"27 scenarios already saved to {GENERATED}.")
        return
    _, generate, _ = make_client()
    for kind in PERSONAS:
        if kind in generated:
            continue
        payload = json.dumps({"policy": POLICY, "customer_type": kind, "count": 3})
        generated[kind] = validate_customers(json.loads(generate(GENERATOR, payload)))
        save_results(generated, GENERATED)
        print(f"Saved {kind} ({len(generated)}/{len(PERSONAS)} personas).", flush=True)
    print(f"Review expected outcomes in {GENERATED} before the full benchmark.")


def generated_cases(pilot):
    generated = read_json(GENERATED, {})
    required = PERSONAS[:1] if pilot else PERSONAS
    if any(kind not in generated for kind in required):
        raise SystemExit("Generate the customer scenarios first with benchmark.py generate.")
    return [
        Case(id=f"generated-{kind}-{index}", sample_failure="This case needs a policy check.",
             customer_type=kind, **{key: row[key] for key in (
                 "message", "follow_up", "expected", "sections", "should_hand_off", "goal", "feeling"
             )})
        for kind in required
        for index, row in enumerate(validate_customers(generated[kind]), 1)
    ]


def schedule(pilot):
    edge, fairness = load_fixed()
    generated = generated_cases(pilot)
    if pilot:
        return [(case, 1) for case in (generated[0], edge[0], fairness[0])]
    return ([(case, trial) for case in generated + edge for trial in range(1, 6)]
            + [(case, trial) for case in fairness for trial in range(1, 4)])


def run(pilot):
    jobs = schedule(pilot)
    model, judge, reply = make_client()
    fingerprint = sha256(repr((jobs, model, POLICY)).encode()).hexdigest()
    checkpoint = ROOT / "data/benchmark_pilot_checkpoint.json" if pilot else CHECKPOINT
    state = read_json(checkpoint, {"fingerprint": fingerprint, "audit_id": uuid4().hex, "rows": []})
    if state["fingerprint"] != fingerprint:
        raise SystemExit(f"Inputs changed. Archive {checkpoint.name} before starting a new run.")
    rows = state["rows"]
    done = len(rows) // 2
    for case, trial in jobs[done:]:
        pair = run_audit([case], 1, judge, generate_reply=reply,
                         start_trial=trial, audit_id=state["audit_id"])
        errors = [row["error"] for row in pair if row["error"]]
        if errors:
            raise SystemExit(f"Paused at {case.id}, trial {trial}: {errors[0]} "
                             "Completed pairs are checkpointed. Rerun the same command to resume.")
        rows.extend(pair)
        save_results(state, checkpoint)
        print(f"{len(rows)}/{len(jobs) * 2} conversations saved.", flush=True)
    save_results(rows)
    print(f"Exported {len(rows)} conversations to data/results.json.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "pilot", "full"))
    args = parser.parse_args()
    if args.action == "generate":
        generate_customers()
    else:
        run(pilot=args.action == "pilot")


if __name__ == "__main__":
    main()
