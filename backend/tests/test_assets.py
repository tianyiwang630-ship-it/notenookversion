import pytest

from backend.app.services.assets import validate_mindmap, validate_quiz


def test_validate_mindmap_accepts_tree_with_sources():
    data = {
        "title": "Demo",
        "summary": "Overview",
        "nodes": [
            {
                "id": "n1",
                "label": "Concept",
                "source_chunk_ids": ["c1"],
                "children": [{"id": "n2", "label": "Detail", "source_chunk_ids": ["c2"], "children": []}],
            }
        ],
    }

    assert validate_mindmap(data)["title"] == "Demo"


def test_validate_quiz_requires_ten_single_choice_questions():
    data = {
        "title": "Quiz",
        "questions": [
            {
                "id": f"q{i}",
                "question": f"Question {i}?",
                "options": ["A", "B", "C", "D"],
                "answer": "A",
                "explanation": "Because the source says so.",
                "source_chunk_ids": ["c1"],
            }
            for i in range(9)
        ],
    }

    with pytest.raises(ValueError):
        validate_quiz(data)
