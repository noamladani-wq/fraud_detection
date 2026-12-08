# making ai agents

import os
from pathlib import Path
from anthropic import Anthropic
from dotenv import load_dotenv
load_dotenv()


model =  "claude-sonnet-4-6"

client = Anthropic()
fixture = Path("/Users/noamladani/Downloads/Fraud Detection /synthetic_fraud_dataset.csv")




# Create the Agent
agent = client.beta.agents.create(
    name = "fraud-iterate",
    model = model, 
    system = (
    "You are an fraud analyst detector. Your job is to detect fraud."
    "You analyze the data by checking for outstanding patterns from the normal"
    "Stop when a detection takes place."
    ),
    tools = [{
        "type": "agent_toolset_20260401",
        "default_config":{
            "enabled": True,
            "permission_policy": {"type": "always_allow"},
        },
        }
    ]
)



# Creating the environment
env = client.beta.environments.create(
    name = "fraud_cookbook-env",
    config = {"type": "cloud",
              "networking": {"type": "limited"}},
)



# Stap 3: upload het bestand, krijg een file ID terug
dataset_file = client.beta.files.upload(
    file=("synthetic_fraud_dataset.csv", fixture.read_bytes(), "text/csv")
)
print(f"uploaded: {dataset_file.id}")


MOUNT_PATH = f"/mnt/session/uploads/{fixture.name}"

# Creating a session
session = client.beta.sessions.create(
    environment_id=env.id,
    agent = {"type": "agent", "id": agent.id, 
             "version": agent.version},
    title="Fraud detection session",
    resources=[
        {
            "type": "file",
            "file_id": dataset_file.id,
            "mount_path": f"/mnt/session/uploads/{fixture.name}",
        }
    ],
)


# Drive the agent and watch it work
with client.beta.sessions.events.stream(session.id) as stream:
    client.beta.sessions.events.send(
        session_id = session.id,
        events = [{
            "type": "user.message",
            "content": [
                {
                    "type" : "text",
                    "text": (
                        f"The fraud dataset is at {MOUNT_PATH}. Analyze it for "
                        "fraud patterns: look at Transaction_Amount, Account_Balance, "
                        "Device_Type, Location, Merchant_Category, Card_Type, Risk_Score "
                        "and Is_Weekend relative to Fraud_Label. Report the strongest "
                        "patterns you find and stop once you've identified them."
                    ),
                }
            ],
        }
        ],
    )
    print("--- iterate loop ---")
    for ev in stream:
        match ev.type:
            case "agent.message":
                for b in ev.content:
                    if b.type == "text":
                        print(b.text, end="")
            case "agent.tool_use":
                print(f"\n[{ev.name}]")
            case "session.status_idle" if ev.stop_reason and ev.stop_reason.type == "end_turn":
                break
            case "session.status_terminated":
                break



# Verify
# eerste ronde is klaar, nu een verify-stap
    print("\n\n--- verify loop ---")
    client.beta.sessions.events.send(
        session_id=session.id,
        events=[{
            "type": "user.message",
            "content": [{
                "type": "text",
                "text": (
                    "Verify your findings by re-running the cross-tabulation "
                    "for Failed_Transaction_Count_7d=4 and Risk_Score>=0.9 "
                    "independently, and confirm the exact row counts and "
                    "percentages match what you reported. Also check whether "
                    "these two rules overlap (i.e. how many rows satisfy both)."
                ),
            }],
        }],
    )

    for ev in stream:
        match ev.type:
            case "agent.message":
                for b in ev.content:
                    if b.type == "text":
                        print(b.text, end="")
            case "agent.tool_use":
                print(f"\n[{ev.name}]")
            case "session.status_idle" if ev.stop_reason and ev.stop_reason.type == "end_turn":
                break
            case "session.status_terminated":
                break





print("\n--- klaar ---")

# Sessie moet idle zijn (net gebeurd) voordat je kunt opruimen
client.beta.sessions.archive(session.id)
client.beta.environments.archive(env.id)
print("session en environment gearchiveerd")
