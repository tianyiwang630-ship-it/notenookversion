from typing import Any


def validate_mindmap(data: dict[str, Any]) -> dict[str, Any]:
    _require_string(data, "title")
    _require_string(data, "summary")
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Mindmap must include at least one node")
    for node in nodes:
        _validate_node(node)
    return data


def validate_quiz(data: dict[str, Any]) -> dict[str, Any]:
    _require_string(data, "title")
    questions = data.get("questions")
    if not isinstance(questions, list) or len(questions) != 10:
        raise ValueError("Quiz must include exactly 10 questions")

    for question in questions:
        _require_string(question, "id")
        _require_string(question, "question")
        _require_string(question, "answer")
        _require_string(question, "explanation")
        options = question.get("options")
        if not isinstance(options, list) or len(options) != 4 or not all(isinstance(option, str) for option in options):
            raise ValueError("Each quiz question must include four options")
        if question["answer"] not in options:
            raise ValueError("Quiz answer must match one option")
        _require_string_list(question, "source_chunk_ids")
    return data


def _validate_node(node: dict[str, Any]) -> None:
    _require_string(node, "id")
    _require_string(node, "label")
    _require_string_list(node, "source_chunk_ids")
    children = node.get("children", [])
    if not isinstance(children, list):
        raise ValueError("Mindmap children must be a list")
    for child in children:
        _validate_node(child)


def _require_string(data: dict[str, Any], key: str) -> None:
    if not isinstance(data.get(key), str) or not data[key].strip():
        raise ValueError(f"Missing string field: {key}")


def _require_string_list(data: dict[str, Any], key: str) -> None:
    value = data.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"Missing string list field: {key}")
