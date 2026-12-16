"""Select the least expensive path before planning."""

from app.context import amendment, norm, places, policy_intent
from app.input_guard import main as screen


def main(question: str) -> dict:
    gate = screen(question)
    if gate["action"] == "route":
        q = norm(question)
        if amendment(q, places(q)) or policy_intent(q):
            gate["action"] = "rules"
    return {
        "action": gate["action"],
        "message": gate["message"],
        "question": gate["question"],
        "proposal": "{}",
    }
