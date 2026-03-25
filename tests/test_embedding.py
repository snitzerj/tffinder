from tffinder.similarity.embed import hashed_embedding


def test_hashed_embedding_deterministic():
    first = hashed_embedding("Legacy Optimus Prime")
    second = hashed_embedding("Legacy Optimus Prime")
    assert first == second
    assert len(first) == 128


def test_hashed_embedding_handles_empty():
    vector = hashed_embedding("")
    assert sum(vector) == 0
