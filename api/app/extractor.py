import re
from typing import Dict, List


ACTION_PREFIX = re.compile(r"^(action[:\-]|\-|\*|\d+\.)", re.IGNORECASE)
OWNER_PATTERN = re.compile(r"@([A-Za-z0-9_.-]+)")
DATE_PATTERN = re.compile(r"(?:due|by)\s+([0-9]{4}-[0-9]{2}-[0-9]{2})", re.IGNORECASE)
PRIORITY_PATTERN = re.compile(r"\b(p[0-3]|high|med(ium)?|low)\b", re.IGNORECASE)


def extract_actions(raw_notes: str) -> List[Dict[str, str]]:
    """
    Very small rule-based extractor to pull likely action items from raw notes.
    - Treat bullet/numbered lines or lines starting with 'action' as candidates.
    - Extract owner mentions like @alex, due dates like 2025-01-01, and simple priorities.
    """
    actions: List[Dict[str, str]] = []

    for line in raw_notes.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if not ACTION_PREFIX.match(candidate):
            continue

        normalized = ACTION_PREFIX.sub("", candidate).strip()
        if not normalized:
            continue

        owner_match = OWNER_PATTERN.search(normalized)
        due_match = DATE_PATTERN.search(normalized)
        priority_match = PRIORITY_PATTERN.search(normalized)

        action: Dict[str, str] = {"title": normalized, "status": "open"}

        if owner_match:
            action["owner"] = owner_match.group(1)
        if due_match:
            action["due_date"] = due_match.group(1)
        if priority_match:
            action["priority"] = priority_match.group(0).lower()

        # Confidence is low by default and nudged up when we found hints.
        hints = sum(bool(m) for m in (owner_match, due_match, priority_match))
        action["confidence"] = round(0.55 + 0.1 * hints, 2)
        actions.append(action)

    return actions
