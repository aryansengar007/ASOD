import argparse
import time
from pathlib import Path
from typing import Sequence

import numpy as np

from src.preprocessing.pan_loader import (
    PanPC11Loader,
    normalize_for_similarity,
)
from src.similarity.passage_document_retriever import (
    PassageDocumentRetriever,
)
from src.similarity.passage_segmentation import segment_document
from src.similarity.evaluate_pan_tfidf import (
    CORPUS_ROOT,
    load_evaluation_data,
)

INDEX_DIR = Path(r"D:\ASOD_INDEXES\PAN_PC11\protocol_a_passage_tfidf")

K_VALUES = (1, 5, 10, 20, 50, 100)
TOP_K = 100


def prepare_target_passages(
    loader: PanPC11Loader,
    target_ids: Sequence[str],
) -> tuple[list[str], np.ndarray]:
    """Segment original target text, then normalize each passage separately."""

    passages = []
    owners = []

    for target_index, target_id in enumerate(target_ids):
        original_text = loader.load_text(target_id)
        document_passages = segment_document(target_id, original_text)
        if not document_passages:
            raise ValueError(f"No passages generated for evaluation target: {target_id}")

        for passage in document_passages:
            normalized = normalize_for_similarity(passage["text"])
            if not normalized:
                raise ValueError(
                    f"Normalized passage is empty: {passage['passage_id']}"
                )
            passages.append(normalized)
            owners.append(target_index)

    return passages, np.asarray(owners, dtype=np.int32)


def evaluate(
    retriever: PassageDocumentRetriever,
    loader: PanPC11Loader,
    targets: Sequence[str],
    positive_sources: dict[str, set[str]],
    query_batch_size: int = 32,
    max_query_matrix_bytes: int = 256 * 1024**2,
    max_query_cache_read_bytes: int = 1024**4,
    progress: bool = True,
    checkpoint_path: Path | None = None,
    checkpoint_every_chunks: int = 100,
) -> dict[int, dict[str, float]]:
    """Evaluate passage retrieval using the existing Protocol A metrics."""

    if not targets:
        raise ValueError("Evaluation targets cannot be empty.")

    missing_positives = [target_id for target_id in targets if not positive_sources.get(target_id)]
    if missing_positives:
        raise ValueError(
            "Every evaluation target must have at least one known-positive source."
        )

    evaluation_started = time.perf_counter()
    total_targets = len(targets)
    total_positive_pairs = sum(len(positive_sources[target]) for target in targets)

    print("\n========== PASSAGE RETRIEVAL EVALUATION ==========")
    print(f"Evaluation targets: {total_targets:,}")
    print(f"Known-positive pairs: {total_positive_pairs:,}")
    print(f"Reference documents: {retriever.document_count:,}")
    print(f"Retrieval cutoff: {TOP_K}")

    query_passages, query_owner = prepare_target_passages(loader, targets)
    print(f"Prepared target passages: {len(query_passages):,}")

    results, profile = retriever.retrieve_passages(
        query_passages=query_passages,
        query_owner=query_owner,
        target_count=total_targets,
        top_k=TOP_K,
        query_batch_size=query_batch_size,
        max_query_matrix_bytes=max_query_matrix_bytes,
        max_query_cache_read_bytes=max_query_cache_read_bytes,
        progress=progress,
        checkpoint_path=checkpoint_path,
        checkpoint_every_chunks=checkpoint_every_chunks,
    )

    if len(results) != total_targets:
        raise RuntimeError("Retriever returned an unexpected number of result lists.")

    target_hits = {k: 0 for k in K_VALUES}
    pair_hits = {k: 0 for k in K_VALUES}
    reciprocal_rank_sums = {k: 0.0 for k in K_VALUES}

    for target_index, target_id in enumerate(targets):
        ranked_results = results[target_index]
        positives = positive_sources[target_id]
        ranked_sources = {
            item["document_id"]: rank
            for rank, item in enumerate(ranked_results, start=1)
        }

        best_positive_rank = min(
            (ranked_sources[source_id] for source_id in positives if source_id in ranked_sources),
            default=None,
        )

        for k in K_VALUES:
            if best_positive_rank is not None and best_positive_rank <= k:
                target_hits[k] += 1
                reciprocal_rank_sums[k] += 1.0 / best_positive_rank

            pair_hits[k] += sum(
                1
                for source_id in positives
                if ranked_sources.get(source_id, TOP_K + 1) <= k
            )

    metrics = {}
    for k in K_VALUES:
        metrics[k] = {
            "target_recall": target_hits[k] / total_targets,
            "pair_recall": pair_hits[k] / total_positive_pairs,
            "mrr": reciprocal_rank_sums[k] / total_targets,
        }
    profile["evaluation_wall_seconds"] = time.perf_counter() - evaluation_started

    print("\nK\tTarget Recall\tPair Recall\tMRR")
    for k in K_VALUES:
        metric = metrics[k]
        print(
            f"@{k}\t{metric['target_recall']:.4f}\t\t"
            f"{metric['pair_recall']:.4f}\t\t{metric['mrr']:.4f}"
        )

    print("\n========== PASSAGE RETRIEVAL PROFILE ==========")
    for key in (
        "query_cache_mode",
        "total_query_passages",
        "query_batch_size",
        "query_batches",
        "query_passages_vectorized",
        "reference_chunks_loaded",
        "checkpoint_enabled",
        "checkpoint_resumed_from_chunk",
        "checkpoint_every_chunks",
        "checkpoint_last_saved_chunk",
        "query_batch_chunk_operations",
        "reference_passages_processed",
        "theoretical_query_reference_pairs",
        "similarity_nonzero_entries",
        "query_csr_bytes",
        "query_cache_disk_bytes",
        "estimated_query_cache_read_bytes",
        "actual_query_cache_read_bytes",
        "parent_score_bytes",
        "reference_chunk_peak_bytes",
        "similarity_result_peak_bytes",
        "vectorization_seconds",
        "query_cache_write_seconds",
        "query_cache_read_seconds",
        "reference_chunk_load_seconds",
        "multiplication_seconds",
        "aggregation_seconds",
        "total_wall_seconds",
        "evaluation_wall_seconds",
        "peak_rss_bytes",
        "throughput_theoretical_query_reference_pairs_per_second",
    ):
        print(f"{key}: {profile.get(key)}")

    print("\n========== EVALUATION COMPLETE ==========")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate PAN-PC-11 passage-level retrieval."
    )
    parser.add_argument(
        "--split",
        choices=("validation", "test"),
        default="validation",
        help="Evaluation split.",
    )
    parser.add_argument(
        "--corpus-root",
        type=Path,
        default=CORPUS_ROOT,
        help="PAN-PC-11 corpus root directory.",
    )
    parser.add_argument(
        "--index-dir",
        type=Path,
        default=INDEX_DIR,
        help="Existing passage index directory.",
    )
    parser.add_argument(
        "--query-batch-size",
        type=int,
        default=32,
        help="Maximum number of query passages vectorized per batch.",
    )
    parser.add_argument(
        "--max-query-matrix-mib",
        type=int,
        default=256,
        help="In-memory query CSR cache threshold in MiB.",
    )
    parser.add_argument(
        "--max-query-cache-read-gib",
        type=int,
        default=1024,
        help="Maximum estimated repeated disk-cache reads in GiB.",
    )
    parser.add_argument(
        "--checkpoint-path",
        type=Path,
        default=None,
        help="Optional atomic retrieval checkpoint file; an existing file is resumed.",
    )
    parser.add_argument(
        "--checkpoint-every-chunks",
        type=int,
        default=100,
        help="Save a checkpoint after this many completed reference chunks.",
    )
    args = parser.parse_args()

    if args.max_query_matrix_mib < 1 or args.max_query_cache_read_gib < 1:
        parser.error("Memory and cache-read limits must be positive.")
    if args.query_batch_size < 1:
        parser.error("--query-batch-size must be positive.")
    if args.checkpoint_every_chunks < 1:
        parser.error("--checkpoint-every-chunks must be positive.")
    if not args.index_dir.is_dir():
        raise FileNotFoundError(f"Passage index not found: {args.index_dir}")

    print("Loading passage document retriever...")
    retriever = PassageDocumentRetriever(args.index_dir)
    print("Loading PAN-PC-11 corpus...")
    loader = PanPC11Loader(args.corpus_root)
    print("Loading Protocol A evaluation data...")
    targets, positive_sources = load_evaluation_data(
        args.split,
        set(retriever.documents),
    )
    if not targets:
        raise RuntimeError("No evaluation targets were selected.")

    print(f"Selected {args.split} targets: {len(targets):,}")
    evaluate(
        retriever,
        loader,
        targets,
        positive_sources,
        query_batch_size=args.query_batch_size,
        max_query_matrix_bytes=args.max_query_matrix_mib * 1024**2,
        max_query_cache_read_bytes=args.max_query_cache_read_gib * 1024**3,
        checkpoint_path=args.checkpoint_path,
        checkpoint_every_chunks=args.checkpoint_every_chunks,
    )


if __name__ == "__main__":
    main()
