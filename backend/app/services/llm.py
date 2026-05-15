import json
import math
from typing import Any, Protocol

from openai import OpenAI

from backend.app.core.config import Settings


class EmbeddingClient(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class ChatClient(Protocol):
    def answer(self, question: str, contexts: list[dict[str, Any]], history: list[dict[str, Any]]) -> str:
        ...

    def generate_json(self, task: str, contexts: list[dict[str, Any]]) -> dict[str, Any]:
        ...


class MissingChatClient:
    def __init__(self, missing: list[str] | None = None):
        self.missing = missing or ["OPENAI_API_KEY"]

    def answer(self, question: str, contexts: list[dict[str, Any]], history: list[dict[str, Any]]) -> str:
        raise RuntimeError(f"{', '.join(self.missing)} is required for LLM chat generation")

    def generate_json(self, task: str, contexts: list[dict[str, Any]]) -> dict[str, Any]:
        raise RuntimeError(f"{', '.join(self.missing)} is required for LLM asset generation")


class OpenAICompatibleChatClient:
    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required")
        if not settings.chat_model:
            raise ValueError("CHAT_MODEL is required")

        kwargs: dict[str, str] = {"api_key": settings.openai_api_key}
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        self.client = OpenAI(**kwargs)
        self.chat_model = settings.chat_model

    def answer(self, question: str, contexts: list[dict[str, Any]], history: list[dict[str, Any]]) -> str:
        messages = [
            {
                "role": "system",
                "content": "你是一个资料问答助手。只能基于给定资料回答；如果资料不足，请说明无法从资料中确认。",
            }
        ]
        messages.extend({"role": item["role"], "content": item["content"]} for item in history[-8:])
        messages.append({"role": "user", "content": _context_prompt(contexts, question)})
        response = self.client.chat.completions.create(model=self.chat_model, messages=messages)
        return response.choices[0].message.content or ""

    def generate_json(self, task: str, contexts: list[dict[str, Any]]) -> dict[str, Any]:
        prompt = _asset_prompt(task, contexts)
        response = self.client.chat.completions.create(
            model=self.chat_model,
            messages=[
                {"role": "system", "content": "你只输出合法 JSON，不要使用 Markdown 代码块。"},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
        )
        return json.loads(response.choices[0].message.content or "{}")


class FakeChatClient:
    def answer(self, question: str, contexts: list[dict[str, Any]], history: list[dict[str, Any]]) -> str:
        if contexts:
            return f"根据资料，{contexts[0]['text']}"
        return "没有找到可用资料。"

    def generate_json(self, task: str, contexts: list[dict[str, Any]]) -> dict[str, Any]:
        source_ids = [context["chunk_id"] for context in contexts[:2]] or ["unknown"]
        if task == "mindmap":
            return {
                "title": "资料思维导图",
                "summary": "基于当前资料生成的结构化概要。",
                "nodes": [
                    {
                        "id": "n1",
                        "label": "核心主题",
                        "source_chunk_ids": source_ids,
                        "children": [
                            {"id": "n2", "label": "关键细节", "source_chunk_ids": source_ids, "children": []}
                        ],
                    }
                ],
            }
        return {
            "title": "资料 Quiz",
            "questions": [
                {
                    "id": f"q{i}",
                    "question": f"第 {i} 题：资料中的关键点是什么？",
                    "options": ["关键点", "无关项 A", "无关项 B", "无关项 C"],
                    "answer": "关键点",
                    "explanation": "题目基于资料片段生成。",
                    "source_chunk_ids": source_ids,
                }
                for i in range(1, 11)
            ],
        }


class LocalEmbeddingClient:
    def __init__(self, model_name: str, local_files_only: bool = True):
        self.model_name = model_name
        self.local_files_only = local_files_only
        self.model = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.model is None:
            from sentence_transformers import SentenceTransformer

            try:
                self.model = SentenceTransformer(self.model_name, local_files_only=self.local_files_only)
            except Exception as exc:
                raise RuntimeError(
                    f"Cannot load local embedding model '{self.model_name}'. "
                    "Set LOCAL_EMBEDDING_MODEL to a downloaded Hugging Face cache model name or a local model folder."
                ) from exc
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()


class FakeEmbeddingClient:
    def __init__(self, dimensions: int = 32):
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_hash_embedding(text, self.dimensions) for text in texts]


def _context_prompt(contexts: list[dict[str, Any]], question: str) -> str:
    source_text = "\n\n".join(
        f"[来源 {index}]\n文档名：{context['doc_name']}\n标题：{context['heading']}\n内容：{context['text']}"
        for index, context in enumerate(contexts, start=1)
    )
    return f"资料如下：\n{source_text}\n\n问题：{question}\n请给出简洁回答，并尽量引用来源。"


def _asset_prompt(task: str, contexts: list[dict[str, Any]]) -> str:
    source_text = "\n\n".join(
        f"chunk_id: {context['chunk_id']}\n文档名：{context['doc_name']}\n标题：{context['heading']}\n内容：{context['text']}"
        for context in contexts
    )
    if task == "mindmap":
        return (
            "基于资料生成树形 JSON 思维导图，格式为 "
            '{"title": string, "summary": string, "nodes": [{"id": string, "label": string, '
            '"source_chunk_ids": string[], "children": []}]}。一级节点 3-5 个，二级节点 2-4 个。\n\n'
            f"{source_text}"
        )
    return (
        "基于资料生成 JSON Quiz，必须恰好 10 道单选题。格式为 "
        '{"title": string, "questions": [{"id": string, "question": string, "options": string[4], '
        '"answer": string, "explanation": string, "source_chunk_ids": string[]}]}。answer 必须等于某个选项。\n\n'
        f"{source_text}"
    )


def _hash_embedding(text: str, dimensions: int = 32) -> list[float]:
    vector = [0.0] * dimensions
    for index, char in enumerate(text.lower()):
        vector[(ord(char) + index) % dimensions] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]
