"""Configurable inspection decision policy.

Confidence is an uncertainty signal. Severity comes from the configured defect
class policy (optionally escalated by defect area), never directly from the
model confidence.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from .config import DECISION_RULES

SEVERITY_ORDER = {"none": 0, "low": 1, "medium": 2, "high": 3}


@lru_cache(maxsize=1)
def load_policy() -> dict:
    if not DECISION_RULES.exists():
        raise FileNotFoundError(f"Decision policy missing: {DECISION_RULES}")
    with DECISION_RULES.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _decision_value(mapping: dict, key: str, default: str) -> str:
    value = str(mapping.get(key, default)).upper()
    return value if value in {"PASS", "MANUAL_REVIEW", "REJECT"} else default


def evaluate(detections: list[dict], confidence_threshold: float) -> dict:
    policy = load_policy()
    severity_map = policy.get("defect_severity", {})
    rules = policy.get("rules", {})
    uncertainty_margin = float(rules.get("uncertainty_margin", 0.05))
    escalation_area = float(rules.get("escalate_medium_to_high_area_ratio", 1.0))

    enriched: list[dict] = []
    any_uncertain = False
    for detection in detections:
        severity = str(severity_map.get(detection["class"], "high")).lower()
        if severity not in SEVERITY_ORDER or severity == "none":
            severity = "high"
        area_ratio = float(detection.get("width", 0)) * float(detection.get("height", 0))
        if severity == "medium" and area_ratio >= escalation_area:
            severity = "high"
        uncertain = float(detection.get("confidence", 0)) < confidence_threshold + uncertainty_margin
        any_uncertain = any_uncertain or uncertain
        enriched.append({
            **detection,
            "severity": severity,
            "area_ratio": round(area_ratio, 6),
            "uncertain": uncertain,
        })

    severities = [item["severity"] for item in enriched]
    severity = max(severities, key=lambda value: SEVERITY_ORDER[value], default="none")

    reasons: list[str] = []
    if not enriched:
        decision = _decision_value(rules, "no_detection_decision", "PASS")
        reasons.append("No defect detections above the operating threshold.")
    elif any_uncertain:
        decision = "MANUAL_REVIEW"
        reasons.append(
            "At least one detection is close to the operating threshold; the model is uncertain."
        )
    elif "high" in severities:
        decision = _decision_value(rules, "high_severity_decision", "REJECT")
        reasons.append("Configured high-severity defect class detected.")
    elif "medium" in severities:
        decision = _decision_value(rules, "medium_severity_decision", "MANUAL_REVIEW")
        reasons.append("Configured medium-severity defect detected.")
    else:
        decision = _decision_value(rules, "low_severity_decision", "PASS")
        reasons.append("Only configured low-severity defects were detected.")

    if any_uncertain:
        reasons.append("Uncertain detections require a human decision.")
    if decision == "REJECT" and rules.get("reject_requires_human_confirmation", True):
        reasons.append("Reject is advisory until confirmed by human review.")

    return {
        "decision": decision,
        "severity": severity,
        "reasons": reasons,
        "requires_human_confirmation": bool(
            decision == "REJECT" or rules.get("review_required", True) or any_uncertain
        ),
        "uncertain_detections": sum(1 for item in enriched if item["uncertain"]),
        "policy_version": policy.get("version", "unknown"),
        "policy_note": "Provisional configurable policy; validate with manufacturing experts.",
        "detections": enriched,
    }
