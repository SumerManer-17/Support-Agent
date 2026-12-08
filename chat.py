"""Interactive chat interface for the Basket Lane support agent.

Run:
    python chat.py

You will be asked for your email (the signed-in customer). Then type messages
just like ChatGPT. The agent replies and shows every tool call it makes.
Type 'quit' or 'exit' to leave.

The agent uses a hybrid approach: a local LLM (Qwen via Ollama, optional) helps
understand intent, but Python code enforces all refund safety rules. Money never
moves without human approval.
"""
from __future__ import annotations

import sys

# Ensure UTF-8 output on Windows consoles (cp1252 cannot encode ₹ etc.)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from support.agent import handle
from support.tools import ToolBox


def main() -> None:
    email = input("Enter your email (signed-in customer): ").strip()
    if not email:
        print("Email is required. Exiting.")
        return

    tools = ToolBox.from_data(email)

    def approve(request: dict) -> bool:
        """Ask a human to approve or reject a refund request."""
        print("\n" + "=" * 50)
        print("  HUMAN APPROVAL REQUIRED")
        print("=" * 50)
        print(f"  Order ID : {request['order_id']}")
        print(f"  Amount   : ₹{request['amount']}")
        print(f"  Reason   : {request['reason']}")
        print("-" * 50)
        ans = input("  Approve this refund? (y/n): ").strip().lower()
        result = ans == "y"
        # Record the approval so request_refund can verify it later, and so the
        # tool-call display shows it during the demo.
        tools._log("approve", dict(request), result)
        print(f"  Approval {'GRANTED' if result else 'REJECTED'}")
        print("=" * 50 + "\n")
        return result

    conversation: list[dict] = []
    print("\nBasket Lane Support Agent")
    print("Type your message and press Enter. Type 'quit' or 'exit' to leave.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_input.lower() in ("quit", "exit"):
            print("Goodbye!")
            break
        if not user_input:
            continue

        conversation.append({"role": "user", "content": user_input})

        calls_before = len(tools.calls)
        result = handle(conversation, tools, approve)
        reply = result["reply"]
        conversation.append({"role": "assistant", "content": reply})

        print(f"\nAgent: {reply}\n")

        # Show only tool calls made during this turn.
        for call in tools.calls[calls_before:]:
            print(f"[Tool used: {call['tool']} with args {call['args']}]")

    print("Session ended.")


if __name__ == "__main__":
    main()
