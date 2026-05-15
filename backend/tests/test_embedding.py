from backend.app.services.llm import FakeEmbeddingClient


def test_fake_embedding_client_supports_chinese_and_english_texts():
    client = FakeEmbeddingClient(dimensions=16)

    vectors = client.embed(["中文资料", "English document"])

    assert len(vectors) == 2
    assert len(vectors[0]) == 16
    assert all(isinstance(value, float) for value in vectors[0])
