# AI Agent Fraud Detection & Human-in-the-Loop Decision System

An experimental AI-powered fraud detection system built using Python and Anthropic's agent framework.

The project explores two approaches to agentic fraud detection:

### 1. Autonomous Fraud Analysis
- AI agent analyzes synthetic transaction data.
- Identifies patterns associated with fraudulent transactions.
- Examines relationships between transaction characteristics and fraud labels.
- Performs an independent verification step on its findings.

### 2. Human-in-the-Loop Fraud Detection
- Uses custom agent tools to make fraud decisions.
- Automatically routes clear-cut cases to decision tools.
- Escalates ambiguous transactions for human review.
- Tracks decisions and tool execution events.
- Demonstrates a simulated human-review workflow.

### Technologies
- Python
- Anthropic API
- AI Agents
- Custom Tool Calling
- Human-in-the-Loop Systems
- Pandas / Data Analysis

**Objective:** Explore how autonomous AI agents can support fraud detection while retaining human oversight for uncertain decisions.
