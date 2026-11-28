import json
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

from src.similarity.evaluate_pan_passages import (
    K_VALUES,
    evaluate,
    prepare_target_passages,
)
from src.similarity.passage_document_retriever import PassageDocumentRetriever
from src.similarity.passage_segmentation import segment_document


def build_tiny_index(
    index_dir: Path,
    reference_texts: list[str],
    parent_codes: list[int],
    documents: list[str],
) -> PassageDocumentRetriever:
    retriever_dir = index_dir / "retriever"
    parent_map_dir = index_dir / "parent_map"
    retriever_dir.mkdir(parents=True)
    parent_map_dir.mkdir()

    n_features = 128
    idf = np.ones(n_features, dtype=np.float32)
    np.save(retriever_dir / "idf.npy", idf)

    hashing_vectorizer = HashingVectorizer(
        n_features=n_features,
        analyzer="word",
        ngram_range=(1, 2),
        alternate_sign=False,
        norm=None,
        lowercase=False,
        strip_accents="unicode",
        dtype=np.float32,
    )

    for chunk_number, start in enumerate(range(0, len(reference_texts), 128)):
        text_batch = reference_texts[start : start + 128]
        matrix = hashing_vectorizer.transform(text_batch).tocsr()
        matrix.data *= idf[matrix.indices]
        matrix = normalize(matrix, norm="l2", copy=False)
        save_npz(
            retriever_dir / f"reference_{chunk_number:04d}.npz",
            matrix,
            compressed=False,
        )

    np.save(
        parent_map_dir / "reference_parent_codes.npy",
        np.asarray(parent_codes, dtype=np.uint32),
    )
    (parent_map_dir / "reference_parent_documents.json").write_text(
        json.dumps(
            {
                "reference_passage_count": len(reference_texts),
                "documents": documents,
            }
        ),
        encoding="utf-8",
    )
    (index_dir / "passage_manifest.json").write_text(
        json.dumps(
            {
                "reference_passage_count": len(reference_texts),
                "reference_document_count": len(documents),
            }
        ),
        encoding="utf-8",
    )

    return PassageDocumentRetriever(index_dir)


def test_query_passages_are_segmented_before_normalization():
    class Loader:
        def load_text(self, document_id):
            return " ".join(
                f"WORD{index}" for index in range(250)
            )

    passages, owners = prepare_target_passages(
        Loader(),
        ["SUSPICIOUS::one.txt", "SUSPICIOUS::two.txt"],
    )

    assert len(passages) == 4
    assert owners.tolist() == [0, 0, 1, 1]
    assert passages[0].startswith("word0 word1")
    assert passages[1].startswith("word150 word151")


def test_segmentation_preserves_offsets_and_merges_a_short_final_passage():
    text = " ".join(f"token{index}" for index in range(205))

    passages = segment_document("SUSPICIOUS::short-tail.txt", text)

    assert len(passages) == 1
    assert passages[0]["token_count"] == 205
    assert passages[0]["start_offset"] == 0
    assert passages[0]["end_offset"] == len(text)
    assert text[passages[0]["start_offset"] : passages[0]["end_offset"]] == text


def test_passage_retrieval_aggregates_global_max_across_batches_and_chunks(
    tmp_path,
    monkeypatch,
):
    references = [f"background passage {index}" for index in range(128)]
    references.extend(["unrelated passage", "omega sigma theta kappa"])
    references[0] = "alpha beta gamma delta"
    parent_codes = [0] * 128 + [1, 1]
    retriever = build_tiny_index(
        tmp_path / "index",
        references,
        parent_codes,
        ["SOURCE::a.txt", "SOURCE::b.txt"],
    )

    transform_calls = []
    original_transform = retriever.vectorizer.transform

    def count_transform(texts):
        transform_calls.append(tuple(texts))
        return original_transform(texts)

    monkeypatch.setattr(retriever.vectorizer, "transform", count_transform)

    results, profile = retriever.retrieve_passages(
        query_passages=[
            "alpha beta gamma delta",
            "omega sigma theta kappa",
            "unrelated target words",
        ],
        query_owner=[0, 0, 1],
        target_count=2,
        top_k=2,
        query_batch_size=1,
        progress=False,
    )

    target_zero = {
        item["document_id"]: item["similarity_score"]
        for item in results[0]
    }
    assert target_zero["SOURCE::a.txt"] == pytest.approx(1.0)
    assert target_zero["SOURCE::b.txt"] == pytest.approx(1.0)
    assert results[0][0]["document_id"] == "SOURCE::a.txt"
    assert len(transform_calls) == 3
    assert profile["query_passages_vectorized"] == 3
    assert profile["query_batches"] == 3
    assert profile["reference_chunks_loaded"] == 2
    assert profile["query_batch_chunk_operations"] == 6
    assert profile["reference_passages_processed"] == 3 * len(references)
    assert profile["theoretical_query_reference_pairs"] == 3 * len(references)
    assert profile["query_cache_mode"] == "memory"
    assert profile["peak_rss_bytes"] > 0


def test_oversized_query_cache_uses_disk_without_revectorizing(tmp_path, monkeypatch):
    references = ["alpha beta gamma delta"] + [
        f"background passage {index}" for index in range(128)
    ]
    retriever = build_tiny_index(
        tmp_path / "index",
        references,
        [0] * len(references),
        ["SOURCE::a.txt"],
    )

    transform_calls = []
    original_transform = retriever.vectorizer.transform

    def count_transform(texts):
        transform_calls.append(tuple(texts))
        return original_transform(texts)

    monkeypatch.setattr(retriever.vectorizer, "transform", count_transform)

    results, profile = retriever.retrieve_passages(
        query_passages=["alpha beta gamma delta", "alpha beta gamma delta"],
        query_owner=[0, 0],
        target_count=1,
        query_batch_size=1,
        max_query_matrix_bytes=1,
        progress=False,
    )

    assert results[0][0]["document_id"] == "SOURCE::a.txt"
    assert profile["query_cache_mode"] == "disk"
    assert profile["query_passages_vectorized"] == 2
    assert len(transform_calls) == 2
    assert profile["reference_chunks_loaded"] == 2
    assert profile["actual_query_cache_read_bytes"] == (
        profile["query_cache_disk_bytes"] * profile["reference_chunks_loaded"]
    )


def test_disk_cache_read_limit_fails_before_loading_reference_chunks(tmp_path):
    references = ["alpha beta gamma delta"] + [
        f"background passage {index}" for index in range(128)
    ]
    retriever = build_tiny_index(
        tmp_path / "index",
        references,
        [0] * len(references),
        ["SOURCE::a.txt"],
    )

    with pytest.raises(MemoryError, match="max_query_cache_read_bytes"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            max_query_matrix_bytes=1,
            max_query_cache_read_bytes=1,
            progress=False,
        )


def test_query_batch_memory_guard_fails_before_vectorization(tmp_path, monkeypatch):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )
    transform_calls = []
    original_transform = retriever.vectorizer.transform

    def count_transform(texts):
        transform_calls.append(tuple(texts))
        return original_transform(texts)

    monkeypatch.setattr(retriever.vectorizer, "transform", count_transform)

    with pytest.raises(MemoryError, match="before vectorization"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            max_query_batch_bytes=1,
            progress=False,
        )

    assert transform_calls == []


def test_parent_score_memory_guard_fails_before_allocation(tmp_path, monkeypatch):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )

    def reject_allocation(*args, **kwargs):
        pytest.fail("parent-score matrix should not be allocated")

    monkeypatch.setattr(
        "src.similarity.passage_document_retriever.np.zeros",
        reject_allocation,
    )

    with pytest.raises(MemoryError, match="before allocation"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            max_parent_scores_bytes=1,
            progress=False,
        )


def test_query_owner_must_reference_an_existing_target(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )

    with pytest.raises(ValueError, match="outside target_count"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[1],
            target_count=1,
            progress=False,
        )


def test_invalid_reference_parent_code_fails_during_retrieval(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [1],
        ["SOURCE::a.txt"],
    )

    with pytest.raises(ValueError, match="Invalid parent codes"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            progress=False,
        )


def test_unexpected_reference_chunk_shape_fails(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )
    save_npz(
        retriever.retriever_dir / "reference_0000.npz",
        retriever.vectorizer.transform(
            ["alpha beta gamma delta", "extra passage"]
        ).tocsr(),
        compressed=False,
    )

    with pytest.raises(ValueError, match="Unexpected matrix shape"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            progress=False,
        )


def test_similarity_memory_guard_cleans_disk_cache_after_exception(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )
    cache_directory = tmp_path / "cache"
    cache_directory.mkdir()

    with pytest.raises(MemoryError, match="upper estimate"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[0],
            target_count=1,
            max_similarity_bytes=1,
            cache_directory=cache_directory,
            progress=False,
        )

    assert list(cache_directory.iterdir()) == []


def test_zero_similarity_sources_are_excluded_from_ranking(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta", "omega sigma theta kappa"],
        [0, 1],
        ["SOURCE::a.txt", "SOURCE::b.txt"],
    )

    results, _ = retriever.retrieve_passages(
        query_passages=["x"],
        query_owner=[0],
        target_count=1,
        progress=False,
    )

    assert results == [[]]


def test_empty_query_collection_returns_one_empty_result_per_target(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )

    results, profile = retriever.retrieve_passages(
        query_passages=[],
        query_owner=[],
        target_count=2,
        progress=False,
    )

    assert results == [[], []]
    assert profile["reference_chunks_loaded"] == 0
    assert profile["query_passages_vectorized"] == 0


def test_query_owner_length_must_match_passages(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )

    with pytest.raises(ValueError, match="one index per query passage"):
        retriever.retrieve_passages(
            query_passages=["alpha beta gamma delta"],
            query_owner=[],
            target_count=1,
            progress=False,
        )


def test_evaluator_preserves_positive_pair_recall_and_mrr(monkeypatch, capsys):
    class FakeRetriever:
        document_count = 3

        def retrieve_passages(self, **kwargs):
            return [
                [
                    {"document_id": "SOURCE::a.txt", "similarity_score": 0.9},
                    {"document_id": "SOURCE::c.txt", "similarity_score": 0.8},
                ],
                [
                    {"document_id": "SOURCE::c.txt", "similarity_score": 0.9},
                    {"document_id": "SOURCE::b.txt", "similarity_score": 0.7},
                ],
            ], {
                "query_cache_mode": "memory",
                "total_query_passages": 3,
                "query_batch_size": 32,
                "query_batches": 1,
                "query_passages_vectorized": 3,
                "reference_chunks_loaded": 1,
                "query_batch_chunk_operations": 1,
                "reference_passages_processed": 3,
                "theoretical_query_reference_pairs": 9,
                "similarity_nonzero_entries": 3,
                "query_csr_bytes": 1,
                "query_cache_disk_bytes": 1,
                "estimated_query_cache_read_bytes": 1,
                "actual_query_cache_read_bytes": 1,
                "parent_score_bytes": 24,
                "reference_chunk_peak_bytes": 1,
                "similarity_result_peak_bytes": 1,
                "vectorization_seconds": 0.0,
                "query_cache_write_seconds": 0.0,
                "query_cache_read_seconds": 0.0,
                "reference_chunk_load_seconds": 0.0,
                "multiplication_seconds": 0.0,
                "aggregation_seconds": 0.0,
                "total_wall_seconds": 0.0,
                "peak_rss_bytes": 1,
                "throughput_theoretical_query_reference_pairs_per_second": 0.0,
            }

    monkeypatch.setattr(
        "src.similarity.evaluate_pan_passages.prepare_target_passages",
        lambda loader, targets: (["one", "two", "three"], np.array([0, 0, 1])),
    )

    metrics = evaluate(
        FakeRetriever(),
        loader=None,
        targets=["target-one", "target-two"],
        positive_sources={
            "target-one": {"SOURCE::a.txt", "SOURCE::c.txt"},
            "target-two": {"SOURCE::b.txt"},
        },
        progress=False,
    )
    output = capsys.readouterr().out

    assert tuple(metrics) == K_VALUES
    assert "evaluation_wall_seconds:" in output
    assert metrics[1]["target_recall"] == pytest.approx(0.5)
    assert metrics[1]["pair_recall"] == pytest.approx(1 / 3)
    assert metrics[1]["mrr"] == pytest.approx(0.5)
    assert metrics[5]["target_recall"] == pytest.approx(1.0)
    assert metrics[5]["pair_recall"] == pytest.approx(1.0)
    assert metrics[5]["mrr"] == pytest.approx(0.75)



def test_retrieval_checkpoint_resumes_after_completed_chunk(tmp_path, monkeypatch):
    references = ["alpha beta gamma delta"] + [
        f"background passage {index}" for index in range(128)
    ]
    retriever = build_tiny_index(
        tmp_path / "index",
        references,
        [0] * len(references),
        ["SOURCE::a.txt"],
    )
    checkpoint = tmp_path / "checkpoints" / "validation.npz"
    kwargs = {
        "query_passages": ["alpha beta gamma delta"],
        "query_owner": [0],
        "target_count": 1,
        "top_k": 1,
        "checkpoint_path": checkpoint,
        "checkpoint_every_chunks": 1,
        "progress": False,
    }

    original_aggregate = __import__(
        "src.similarity.passage_document_retriever",
        fromlist=["update_parent_max_scores"],
    ).update_parent_max_scores
    calls = {"count": 0}

    def fail_on_second_chunk(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("simulated interruption")
        return original_aggregate(*args, **kwargs)

    monkeypatch.setattr(
        "src.similarity.passage_document_retriever.update_parent_max_scores",
        fail_on_second_chunk,
    )
    with pytest.raises(RuntimeError, match="simulated interruption"):
        retriever.retrieve_passages(**kwargs)

    assert checkpoint.is_file()

    monkeypatch.setattr(
        "src.similarity.passage_document_retriever.update_parent_max_scores",
        original_aggregate,
    )
    resumed_results, resumed_profile = retriever.retrieve_passages(**kwargs)

    baseline_results, _ = retriever.retrieve_passages(
        query_passages=["alpha beta gamma delta"],
        query_owner=[0],
        target_count=1,
        top_k=1,
        progress=False,
    )
    assert resumed_results == baseline_results
    assert resumed_profile["checkpoint_resumed_from_chunk"] == 1
    assert resumed_profile["reference_chunks_loaded"] == 1


def test_retrieval_checkpoint_rejects_different_queries(tmp_path):
    retriever = build_tiny_index(
        tmp_path / "index",
        ["alpha beta gamma delta"],
        [0],
        ["SOURCE::a.txt"],
    )
    checkpoint = tmp_path / "checkpoint.npz"
    retriever.retrieve_passages(
        query_passages=["alpha beta gamma delta"],
        query_owner=[0],
        target_count=1,
        checkpoint_path=checkpoint,
        checkpoint_every_chunks=1,
        progress=False,
    )

    with pytest.raises(ValueError, match="query fingerprint"):
        retriever.retrieve_passages(
            query_passages=["different query words"],
            query_owner=[0],
            target_count=1,
            checkpoint_path=checkpoint,
            checkpoint_every_chunks=1,
            progress=False,
        )
