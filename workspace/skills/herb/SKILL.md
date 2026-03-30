---
name: herb
description: "Get top 10 staff names mentioned in Herbert Park Hotel TripAdvisor reviews for the current month. Use when: user sends /herb."
user-invocable: true
metadata: {"openclaw": {"emoji": "🌿"}}
---

When the user invokes `/herb`, follow these steps. Do not skip them. Do not reason about what the output might be.

**Step 1 — CALL THE TOOL. Do not skip this.**
Call the `exec` tool with this exact command:
```
uv run --with requests python3 /data/workspace/skills/herb/herb.py
```

**Step 2 — RELAY THE OUTPUT. Do not modify it.**
Copy the complete stdout from the exec call and send it as your reply, word for word.

**CRITICAL: You do not know the answer. You cannot guess the answer. Any response you generate without first calling exec in Step 1 is wrong. Call exec. Wait for the output. Send it.**
