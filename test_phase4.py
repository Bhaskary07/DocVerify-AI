import json
from pathlib import Path
import pytest

FIXTURES = Path("tests/fixtures/synthetic_docs.json")
PROMPTS_DIR = Path("backend/prompts")
KB_DIR = Path("backend/knowledge_base")


def test_synthetic_dataset_covers_all_categories():
    docs = json.loads(FIXTURES.read_text(encoding="utf-8"))
    categories = {d["category"] for d in docs}
    assert {"valid", "invalid", "expired", "inconsistent", "manipulated"}.issubset(categories)
    assert len(docs) >= 5


@pytest.mark.parametrize(
    "filename",
    [
        "classify_v1.json",
        "extract_v1.json",
        "verify_v1.json",
    ],
)
def test_prompt_templates_are_valid_json(filename: str):
    path = PROMPTS_DIR / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert len(data) > 0


def test_knowledge_base_files_exist():
    expected = {
        "grade_conversion.md",
        "institutions_and_grades.md",
        "templates_and_language.md",
        "verification_rules.md",
    }
    actual = {p.name for p in KB_DIR.glob("*.md")}
    assert expected.issubset(actual)


def test_e2e_evaluation_script_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import scripts.evaluate_phase4 as ev

    out_file = tmp_path / "results.json"
    monkeypatch.setattr(ev, "OUT_JSON", out_file)
    ev.main()

    assert out_file.exists()
    rows = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(rows) == 3
    assert all(0.0 <= r["f1"] <= 1.0 for r in rows)
