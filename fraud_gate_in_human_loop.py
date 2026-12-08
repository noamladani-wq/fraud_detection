# CMA Gate Human in the Loop
import json
import os
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv


from anthropic import Anthropic
from utilities import wait_for_idle_status

load_dotenv()


model =  "claude-sonnet-4-6"

client = Anthropic()
fixture = Path("/Users/noamladani/Downloads/Fraud Detection /synthetic_fraud_dataset.csv")


# Upload policy and receipts
policy = client.beta.files.upload(
    file=("synthetic_fraud_dataset.csv", fixture.read_bytes(), "text/csv")
)

agent = client.beta.agents.create(
    name="fraud_gate",
    model=model,
    system=(
        "You are a fraud reviewer. Read each transaction in "
        "synthetic_fraud_dataset.csv and make exactly ONE tool call per "
        "transaction. Call decide(transaction_id, action, reason) for clear "
        "cases: action='fraud' if Failed_Transaction_Count_7d == 4 or "
        "Risk_Score >= 0.9 (both are 100 percent fraud in this dataset), or "
        "action='non-fraud' if Risk_Score < 0.8 and Failed_Transaction_Count_7d "
        "< 4 (near-zero fraud rate). Call escalate(transaction_id, question) "
        "for ambiguous cases: Risk_Score between 0.8 and 0.9 (roughly 51-62% "
        "fraud rate — a genuine grey zone, not a rule you can resolve alone) "
        "or any transaction that doesn't clearly match either rule above. "
        "Once you've called decide or escalate for a given transaction, that "
        "transaction is finalized — do not call either tool for it again. "
        "After processing all transactions exactly once, stop."
    ),
    tools=[
        {
            "type": "agent_toolset_20260401",
            "default_config": {
                "enabled": True,
                "permission_policy": {"type": "always_allow"},
            },
        },
        {
            "type": "custom",
            "name": "decide",
            "description": "Record a final fraud/non-fraud decision for a clear-cut transaction.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "transaction_id": {"type": "string"},
                    "action": {"type": "string", "enum": ["fraud", "non-fraud"]},
                    "reason": {"type": "string"},
                },
                "required": ["transaction_id", "action", "reason"],
            },
        },
        {
            "type": "custom",
            "name": "escalate",
            "description": "Flag an ambiguous transaction for human review instead of deciding automatically.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "transaction_id": {"type": "string"},
                    "question": {"type": "string"},
                },
                "required": ["transaction_id", "question"],
            },
        },
    ],
)





env = client.beta.environments.create(
    name = "fraud-cookbook-env",
    config={"type": "cloud", "networking": {"type": "limited"}},
)

# Stap 3: upload het bestand, krijg een file ID terug
dataset_file = client.beta.files.upload(
    file=("synthetic_fraud_dataset.csv", fixture.read_bytes(), "text/csv")
)
print(f"uploaded: {dataset_file.id}")


session = client.beta.sessions.create(
    environment_id=env.id,
    agent={"type": "agent",
           "id": agent.id,
           "version": agent.version},
    resources=[
        {
            "type": "file",
            "file_id": dataset_file.id,
            "mount_path": f"/mnt/session/uploads/{fixture.name}",
        }
    ],
    title="Fraud detection session",
)




print(f"Session: {session.id}")









def simulate_human_review(transaction_id: str, question: str) -> str:
    return "reject" if "suspicious" in question.lower() else "approve"



decisions = {}
tool_use_events = {}
responded_to = set()
print("=== Part A: streaming ===")
with client.beta.sessions.events.stream(session.id) as stream:
    client.beta.sessions.events.send(
        session_id=session.id,
        events=[
            {
                "type": "user.message",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Review each transaction in the dataset. For each one, "
                            "make exactly one decide() or escalate() call, then move "
                            "on to the next. Use decide() when the fraud pattern is "
                            "clear-cut. Use escalate() for borderline cases, or when "
                            "a rule like Failed_Transaction_Count_7d == 4 or a high "
                            "Risk_Score might be data leakage rather than a genuine "
                            "signal — flag that concern explicitly in your question."
                        ),
                    }
                ],
            }
        ],
    )


    for ev in stream:
        if ev.type == "agent.custom_tool_use":
            tool_use_events[ev.id] = ev

        elif ev.type == "session.status_idle" and ev.stop_reason:
            if ev.stop_reason.type == "requires_action":
                for event_id in ev.stop_reason.event_ids:
                    if event_id in responded_to:
                        continue
                    tool_ev = tool_use_events[event_id]
                    name, args = tool_ev.name, tool_ev.input
                    transaction_id = args["transaction_id"]
                    if name == "decide":
                        decisions[transaction_id] = {"lane": args["action"], **args}
                        result = {"recorded": True}
                    elif name == "escalate":
                        human = simulate_human_review(transaction_id, args["question"])
                        decisions[transaction_id] = {
                            "lane": "escalated",
                            "human_decision": human,
                            **args,
                        }
                        result = {"human_decision": human}
                    else:
                        result = {"error": f"unknown tool {name}"}
                    client.beta.sessions.events.send(
                        session_id=session.id,
                        events=[
                            {
                                "type": "user.custom_tool_result",
                                "custom_tool_use_id": event_id,
                                "content": [{"type": "text", "text": json.dumps(result)}],
                            }
                        ],
                    )
                    responded_to.add(event_id)
            elif ev.stop_reason.type == "end_turn":   # now nested correctly, checked only when stop_reason exists
                break

        elif ev.type == "session.status_terminated":  # sibling of the outer chain — correct here
            break

wait_for_idle_status(client, session.id)

lanes = Counter(d["lane"] for d in decisions.values())
print(f"\n{len(decisions)} decisions: {dict(lanes)}")    

client.beta.sessions.archive(session.id)
client.beta.environments.archive(env.id)
client.beta.agents.archive(agent.id)
print("archieved")
