import numpy as np
import pytest
from scipy.sparse import csr_matrix

from src.similarity.passage_score_aggregation import (
    update_parent_max_scores,
)


def test_aggregates_maximum_similarity_by_document_pair():
    query_owners = np.array([0, 0, 1, 1], dtype=np.int32)
    reference_parents = np.array([0, 0, 1, 2, 1], dtype=np.uint32)

    similarities = csr_matrix(
        np.array(
            [
                [0.2, 0.8, 0.4, 0.0, 0.0],
                [0.7, 0.0, 0.0, 0.9, 0.0],
                [0.0, 0.6, 0.0, 0.0, 0.3],
                [0.0, 0.0, 0.5, 0.2, 0.0],
            ],
            dtype=np.float32,
        )
    )

    scores = np.zeros((2, 3), dtype=np.float32)

    update_parent_max_scores(
        scores, query_owners, similarities, reference_parents
    )

    expected = np.array(
        [[0.8, 0.4, 0.9], [0.6, 0.5, 0.2]],
        dtype=np.float32,
    )

    np.testing.assert_allclose(scores, expected)


def test_existing_scores_are_never_reduced():
    scores = np.array([[0.9, 0.1]], dtype=np.float32)

    update_parent_max_scores(
        scores,
        np.array([0]),
        csr_matrix([[0.4, 0.7]], dtype=np.float32),
        np.array([0, 1]),
    )

    np.testing.assert_allclose(scores, [[0.9, 0.7]])


def test_non_contiguous_score_matrix_is_updated_in_place():
    backing = np.zeros((2, 4), dtype=np.float32)
    scores = backing[:, ::2]

    assert not scores.flags.c_contiguous

    update_parent_max_scores(
        scores,
        np.array([0, 1]),
        csr_matrix([[0.8], [0.6]], dtype=np.float32),
        np.array([0]),
    )

    np.testing.assert_allclose(scores, [[0.8, 0.0], [0.6, 0.0]])
    np.testing.assert_allclose(
        backing,
        [[0.8, 0.0, 0.0, 0.0], [0.6, 0.0, 0.0, 0.0]],
    )


def test_empty_similarity_matrix_leaves_scores_unchanged():
    scores = np.zeros((2, 2), dtype=np.float32)

    update_parent_max_scores(
        scores,
        np.array([0, 1]),
        csr_matrix((2, 3), dtype=np.float32),
        np.array([0, 1, 1]),
    )

    np.testing.assert_array_equal(scores, np.zeros((2, 2)))


def test_similarity_values_are_clipped_to_valid_range():
    scores = np.zeros((1, 2), dtype=np.float32)

    update_parent_max_scores(
        scores,
        np.array([0, 0]),
        csr_matrix(
            [[1.2, -0.2], [0.0, 0.0]],
            dtype=np.float32,
        ),
        np.array([0, 1]),
    )

    np.testing.assert_allclose(scores, [[1.0, 0.0]])


def test_rejects_wrong_similarity_matrix_shape():
    with pytest.raises(ValueError, match="dimensions"):
        update_parent_max_scores(
            np.zeros((1, 1), dtype=np.float32),
            np.array([0, 0]),
            csr_matrix([[0.5]]),
            np.array([0]),
        )


def test_rejects_invalid_query_owner_index():
    with pytest.raises(ValueError, match="Query owner"):
        update_parent_max_scores(
            np.zeros((1, 1), dtype=np.float32),
            np.array([1]),
            csr_matrix([[0.5]]),
            np.array([0]),
        )


def test_rejects_invalid_reference_parent_code():
    with pytest.raises(ValueError, match="Reference parent"):
        update_parent_max_scores(
            np.zeros((1, 1), dtype=np.float32),
            np.array([0]),
            csr_matrix([[0.5]]),
            np.array([1]),
        )


def test_rejects_non_finite_parent_scores_by_default():
    scores = np.array([[np.nan]], dtype=np.float32)

    with pytest.raises(ValueError, match="parent_scores contains non-finite"):
        update_parent_max_scores(
            scores,
            np.array([0]),
            csr_matrix([[0.5]], dtype=np.float32),
            np.array([0]),
        )


def test_can_skip_repeated_parent_score_validation_explicitly():
    scores = np.array([[np.nan, 0.0]], dtype=np.float32)

    with np.errstate(invalid="ignore"):
        update_parent_max_scores(
            scores,
            np.array([0]),
            csr_matrix([[0.0, 0.7]], dtype=np.float32),
            np.array([0, 1]),
            validate_parent_scores=False,
        )

    assert np.isnan(scores[0, 0])
    assert scores[0, 1] == pytest.approx(0.7)


def test_rejects_non_finite_similarity_values():
    with pytest.raises(ValueError, match="non-finite"):
        update_parent_max_scores(
            np.zeros((1, 1), dtype=np.float32),
            np.array([0]),
            csr_matrix([[np.nan]]),
            np.array([0]),
        )


def test_rejects_dense_similarity_matrix():
    with pytest.raises(TypeError, match="sparse"):
        update_parent_max_scores(
            np.zeros((1, 1), dtype=np.float32),
            np.array([0]),
            np.array([[0.5]]),
            np.array([0]),
        )
