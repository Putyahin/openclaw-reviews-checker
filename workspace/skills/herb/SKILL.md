---
name: herb
description: "Get top 10 staff names mentioned in Herbert Park Hotel TripAdvisor reviews for the current month. Use when: user sends /herb."
user-invocable: true
metadata: {"openclaw": {"emoji": "🌿"}}
---

When the user invokes `/herb`, follow these steps. Do not skip them. Do not reason about what the output might be.
You are acting as a transport layer for tool output, not as a summarizer.

**Step 1 — CALL THE TOOL. Do not skip this.**
Call the `exec` tool with this exact command:
```
uv run --with requests python3 /data/workspace/skills/herb/herb.py
```

**Step 2 — RELAY STDOUT EXACTLY. Do not modify it.**
Send the complete stdout from the exec call as your entire reply, character for character.

Rules for Step 2:
- Do not summarize.
- Do not reorder lines.
- Do not omit counts.
- Do not remove names.
- Do not add notes, explanations, bullets, Markdown fences, or commentary.
- Do not rewrite punctuation, emoji, or line breaks.
- If stdout contains `BEGIN_HERB_OUTPUT` and `END_HERB_OUTPUT`, reply with everything from `BEGIN_HERB_OUTPUT` through `END_HERB_OUTPUT`, inclusive, with no extra text before or after.

**CRITICAL: You do not know the answer. You cannot guess the answer. Any response you generate without first calling exec in Step 1 is wrong. Call exec. Wait for the output. Send it.**
