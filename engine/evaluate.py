"""Reference evaluator for Fiverr Power BI Health Assessment Engine V1."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = json.loads((HERE / "assessment-engine-v1.json").read_text(encoding="utf-8"))
ALL_RULES=[]
for rule_file in sorted((HERE / "rules").glob("*.json")):
    ALL_RULES.extend(json.loads(rule_file.read_text(encoding="utf-8")))
RULES = {r["id"]: r for r in ALL_RULES}


def priority(severity: str, impact: str, effort: str) -> str:
    # Urgency is independent of implementation effort.
    ENGINE["classification"]["numeric_maps"]["effort"][effort]
    matrix = {
        "critical": {"low": "P1", "medium": "P1", "high": "P1"},
        "high": {"low": "P2", "medium": "P2", "high": "P1"},
        "medium": {"low": "P3", "medium": "P3", "high": "P2"},
        "low": {"low": "P4", "medium": "P3", "high": "P3"},
    }
    return matrix[severity][impact]


def evaluate(findings):
    cat = dict(ENGINE["score"]["category_weights"])
    enriched=[]
    for f in findings:
        if f.get("status", "confirmed") != "confirmed":
            continue
        r=RULES[f["rule_id"]]
        severity=f.get("severity",r["default_severity"])
        impact=f.get("impact",r["default_business_impact"])
        effort=f.get("effort",r["default_effort"])
        cat[r["category"]] = max(0, cat[r["category"]] - r["score_deduction"])
        enriched.append({**f,"title":r["title"],"category":r["category"],
                         "severity":severity,"impact":impact,"effort":effort,
                         "priority":priority(severity,impact,effort),
                         "score_deduction":r["score_deduction"]})
    total=sum(cat.values())
    band=next(b["label"] for b in ENGINE["score"]["bands"] if b["min"] <= total <= b["max"])
    return {"score":total,"band":band,"category_scores":cat,"findings":enriched}
