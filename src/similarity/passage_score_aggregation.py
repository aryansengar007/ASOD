import numpy as np
from scipy.sparse import issparse


def update_parent_max_scores(
    parent_scores: np.ndarray,
    query_owner_indices: np.ndarray,
    passage_similarities,
    reference_parent_codes: np.ndarray,
    *,
    validate_parent_scores: bool = True,
) -> None:
    """
    Aggregate sparse passage similarities into document-level maximum scores.

    Each query passage belongs to one suspicious document. Each reference
    passage belongs to one reference document.

    For every suspicious/reference document pair, retain the maximum
    similarity among their passage pairs.

    Updates parent_scores in place.
    """

    if not isinstance(parent_scores, np.ndarray):
        raise TypeError("parent_scores must be a NumPy array")

    if parent_scores.ndim != 2:
        raise ValueError("parent_scores must be a 2D array")

    if not np.issubdtype(parent_scores.dtype, np.floating):
        raise TypeError("parent_scores must have a floating-point dtype")

    if not parent_scores.flags.writeable:
        raise ValueError("parent_scores must be writable")

    if not isinstance(query_owner_indices, np.ndarray):
        raise TypeError("query_owner_indices must be a NumPy array")

    if query_owner_indices.ndim != 1:
        raise ValueError("query_owner_indices must be 1D")

    if not np.issubdtype(query_owner_indices.dtype, np.integer):
        raise TypeError("query_owner_indices must contain integers")

    if not isinstance(reference_parent_codes, np.ndarray):
        raise TypeError("reference_parent_codes must be a NumPy array")

    if reference_parent_codes.ndim != 1:
        raise ValueError("reference_parent_codes must be 1D")

    if not np.issubdtype(reference_parent_codes.dtype, np.integer):
        raise TypeError("reference_parent_codes must contain integers")

    if not issparse(passage_similarities):
        raise TypeError("passage_similarities must be a SciPy sparse matrix")

    query_count = query_owner_indices.size
    reference_passage_count = reference_parent_codes.size

    if passage_similarities.shape != (
        query_count,
        reference_passage_count,
    ):
        raise ValueError(
            "Similarity matrix dimensions do not match query and reference "
            "passage metadata"
        )

    suspicious_document_count, reference_document_count = parent_scores.shape

    if query_count and (
        query_owner_indices.min() < 0
        or query_owner_indices.max() >= suspicious_document_count
    ):
        raise ValueError("Query owner index is outside parent_scores")

    if reference_passage_count and (
        reference_parent_codes.min() < 0
        or reference_parent_codes.max() >= reference_document_count
    ):
        raise ValueError("Reference parent code is outside parent_scores")

    if validate_parent_scores and not np.isfinite(parent_scores).all():
        raise ValueError("parent_scores contains non-finite values")

    if not np.isfinite(passage_similarities.data).all():
        raise ValueError("Similarity matrix contains non-finite values")

    if passage_similarities.nnz == 0:
        return

    # First reduce passage similarities to one maximum per target and
    # reference passage. Then aggregate reference passages by parent.
    # This avoids expanding a high-density sparse matrix into COO row,
    # column, and owner-index arrays.
    for owner in np.unique(query_owner_indices):
        query_rows = np.flatnonzero(query_owner_indices == owner)

        owner_max = (
            passage_similarities[query_rows]
            .max(axis=0)
            .toarray()
            .ravel()
        )

        np.clip(owner_max, 0.0, 1.0, out=owner_max)

        np.maximum.at(
            parent_scores[int(owner)],
            reference_parent_codes.astype(np.int64, copy=False),
            owner_max,
        )
