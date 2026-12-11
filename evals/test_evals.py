import json
from pathlib import Path

EVAL_FILE = Path(__file__).resolve().parent / "eval_cases.json"


def load_eval_cases():
    with EVAL_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def test_eval_suite_meets_requirements():
    cases = load_eval_cases()
    assert len(cases) >= 12, f"Expected at least 12 eval cases, got {len(cases)}"

    adversarial_cases = [c for c in cases if c.get("category") == "adversarial"]
    assert len(adversarial_cases) >= 4, (
        f"Expected at least 4 adversarial cases, got {len(adversarial_cases)}"
    )

    seen_ids = set()
    for case in cases:
        assert "id" in case and case["id"] not in seen_ids
        seen_ids.add(case["id"])
        assert "requirement" in case
        assert "user" in case and "user_id" in case["user"] and "role" in case["user"]