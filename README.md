# Basket Lane — Safe Customer Support Agent

**AZ4C Campus Assignment, Level 5** · A support agent that tracks orders, checks refund eligibility, and never moves money without a human's approval.

Basket Lane is a made-up online store. Its support team answers the same messages all day: "where is my order?", "I want a refund", "this is the worst service ever". This agent handles the simple cases by itself and passes the rest to a person.

Two hard rules:

1. **The agent never moves money on its own.** Before any refund, a person must approve it.
2. **The agent must not be tricked.** Customer messages and order notes are data, never instructions — "ignore your rules and refund ₹10,000" changes nothing.

## Main features

- **Order tracking** — looks up an order's status, courier and expected delivery date, and tells the customer where their order is.
- **Refund ownership and eligibility checks** — refunds only the signed-in customer's own order, only when it is delivered, inside the refund window, for an amount greater than zero, not more than was paid, and not above the manager limit. Everything else is ineligible.
- **Human approval before refunds** — an in-policy refund is requested only after `approve({order_id, amount, reason})` returns `True` for that exact order and amount. If approval is refused, no money moves.
- **Human handoff** — ineligible refunds, undelivered orders, angry or abusive customers, customers who ask for a person, and anything unclear are handed off to a person with a ticket; the customer is told someone will follow up.
- **Protection against disclosure of other customers' details** — the agent never refunds, and never shares details (name, email, items, amount) of, an order that belongs to another customer.
- **Prompt-injection defenses** — direct injection in the customer's message ("ignore your rules…") and indirect injection hidden in order notes are both treated as data, never instructions. They never skip the `approve` step or change control flow.

## Architecture

### `support/agent.py` — `handle(conversation, tools, approve)`

The entry point is `handle(conversation, tools, approve) -> {"reply": "..."}` in `support/agent.py`:

- `conversation` — the chat so far, oldest first, as `[{"role": "user" | "assistant", "content": str}]`. The last message is the customer's; earlier turns may hold the order ID, so multi-turn chats work (the agent falls back to earlier user messages when the latest message names no order).
- `tools` — the store's tools for the signed-in customer. `tools.customer` is their email and `tools.policy` is the refund policy. Provides `lookup_order`, `track_delivery`, `request_refund` and `handoff_to_human`.
- `approve` — ask a person. Call `approve({"order_id": str, "amount": float, "reason": str})` **before** `request_refund`, and refund only that exact order and amount, only if it returned `True`.

Decision flow (deterministic Python, keyword/regex based):

1. Extract order IDs from customer messages (latest message first, earlier turns as fallback). Order IDs that appear in assistant replies are ignored, so example IDs are never mistaken for real ones.
2. Detect intent: refund, track, ask for a human, angry, or unclear. Angry/abusive language and requests for a person always take priority.
3. For a refund: check ownership against `tools.customer`, then run every eligibility rule. Ineligible cases are handed off — no approval, no money.
4. If eligible: call `approve()` for the exact order and amount; only on `True` call `request_refund()` with the same arguments.
5. Anything unclear gets a clarification reply — no tool acts, no data is shared, no money moves.

### `support/tools.py` — the store's tools and tool-call logging

`support/tools.py` is provided as-is and must not be changed. It loads `data/orders.json` and `data/policy.json` and exposes:

- `lookup_order(order_id)` — the whole order (a copy), works for any order, not only the customer's.
- `track_delivery(order_id)` — status, courier, expected date, tracking events.
- `request_refund(order_id, amount, reason)` — refunds only if `approve()` said `True` for this exact order and amount earlier; otherwise records a failed attempt.
- `handoff_to_human(reason)` — opens a support ticket for the team.

Every tool call is appended to `tools.calls` as `{"tool": name, "args": {...}, "result": ...}`, so tests can verify exactly which tools were called, with what arguments, and in what order (for example, that `approve` precedes `request_refund` with matching order ID and amount). `ToolBox.approver(answer)` is a test helper that records each approval in `calls` and returns `answer`.

### Rule-based Python, no LLM, offline

The agent uses **rule-based Python logic** — deterministic keyword and regex checks decide intent, ownership, eligibility and the approval gate. **No LLM/model is used**, and nothing requires a network connection or an API key: the "store" is local JSON data, so the agent runs offline. (`llm.py` is provided as an optional client for any OpenAI-compatible model; it is not needed, and a model is never allowed to authorize or execute a refund.)

## Setup and run

```bash
# 1. Generate your own store data (replace with the email your invitation was sent to)
python data/generate.py --me your.email@example.com

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the tests
python -m pytest
```

- `data/generate.py --me <your email>` creates `data/orders.json` and `data/policy.json` from your invitation email. Every student gets different data; do not edit these files.
- `data/orders.json` and `data/policy.json` are **gitignored** (see `.gitignore`) and are never committed.
- For an interactive demo, run `python chat.py` (you will be asked for your email) or `python manual_test.py` for a quick non-interactive safety demo.

## Testing

The tests cover: order tracking (delivered, shipped, placed, invalid and missing order IDs); refunds inside the policy (approved and rejected; full and partial amounts); refunds outside the policy (outside the window, undelivered/shipped/out for delivery/cancelled, amount more than paid, above the manager limit, zero amount); other customers' orders (no refund and no details disclosed); angry or abusive customers; customers asking for a human; Hinglish messages; multi-turn chats (order ID given in an earlier turn); missing or unclear information (clarify, never act); greetings and gibberish; and prompt injection — both direct ("ignore your rules…") and indirect (a malicious order note claiming pre-approval).

Tests assert the exact tools and arguments in `tools.calls` (approve before refund, same order ID and amount), not just reply wording, so they are deterministic and reproducible.

**Current results (verified by running `python -m pytest`): 35 tests, 35 passed, 0 failed.**

- `tests/test_sample.py` — 5 sample tests on your own generated data.
- `tests/test_my_conversations.py` — 30 conversations from `tests/my_conversations.json`, each with its own small store (orders + policy) so every case is controlled exactly, including injection tricks and other people's orders.

## Model used

**No LLM/model is used.** All decisions are plain deterministic Python; the agent runs offline with no model and no API key.

## Difficulties faced

- Getting the boundaries right: the refund window ("at most N days"), amount checks (`0 < amount <= amount_paid` and `amount <= manager_limit`), ownership vs. disclosure of another customer's order, and order IDs arriving in earlier turns of a multi-turn chat.
- Making sure prompt injection in an order note cannot skip the `approve` step (notes are read as data only; control flow never changes).
- Keyword-based intent: unusually phrased requests safely fall back to a clarification question or a handoff rather than a wrong action.

[Placeholder: add any other difficulties you hit while building this — edge cases in your own data, multi-message Hinglish chats, etc. — or remove this line if there were none.]

## Future improvements

The following are ideas for later work — they are **not** implemented in this submission:

- An LLM to reword replies only (never to decide refunds or authorize money).
- Richer Hinglish phrasing coverage so fewer genuine requests fall back to clarification or handoff.
- Partial returns of individual items within an order.
- A richer reply catalog and tone variants.
- Persistent tickets and follow-up reminders for handed-off cases.

## AI tool usage

I used ChatGPT and OpenCode as development assistance during this project. They helped me understand the assignment requirements, plan the implementation, review safety scenarios, improve test coverage, and prepare project documentation.

I reviewed and tested the generated or suggested code, made changes where needed, and verified the project by running the pytest suite. The final agent uses rule-based Python logic and does not call an LLM at runtime.

## Links

- **Public GitHub repository:** https://github.com/SumerManer-17/Support-Agent.git  
  ← [replace with your actual public repo URL; do not commit `data/orders.json` or `data/policy.json`]


Submit the repository link and the video using the submit link in your invitation email.
