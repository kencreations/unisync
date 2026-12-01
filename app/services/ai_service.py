"""Future explanation adapter; all numerical decisions remain in Python."""
from typing import Protocol

class ExplanationProvider(Protocol):
    def explain(self, authorized_context: dict) -> str: ...

class RuleBasedExplainer:
    def explain(self, authorized_context: dict) -> str:
        plan = authorized_context
        count = sum('date' in item for item in plan['sessions'])
        unallocated = sum(item.get('unallocated_hours', 0) for item in plan['sessions'])
        return (f"Your plan has {count} proposed study sessions and {unallocated:g} unallocated hours. "
                f"Your remaining allowance is PHP {plan['budget']['remaining']:.2f}. "
                "Review the suggested times before approving them.")
