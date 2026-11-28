from tests.analyze_matching_block_information import (
    build_randomized_pairs,
    build_randomized_context_scores,
)


def make_record(annotation_id, source_context, target_context):
    return {
        "annotation_id": annotation_id,
        "source_context": source_context,
        "target_context": target_context,
    }


def test_randomized_context_baseline_is_reproducible():
    records = [
        make_record("one", ["alpha", "beta"], ["gamma"]),
        make_record("one", ["delta"], ["epsilon"]),
        make_record("two", ["zeta"], ["eta"]),
        make_record("three", ["theta"], ["iota"]),
    ]

    first = build_randomized_context_scores(records, 42)
    second = build_randomized_context_scores(records, 42)

    assert first == second
    assert len(first) == len(records)


def test_randomized_context_baseline_handles_insufficient_data():
    assert build_randomized_context_scores([], 42) == []
    assert build_randomized_context_scores(
        [make_record("one", ["alpha"], ["beta"])],
        42,
    ) == []


def test_randomized_context_pairs_never_use_the_same_annotation():
    records = [
        make_record("one", ["alpha"], ["gamma"]),
        make_record("one", ["delta"], ["epsilon"]),
        make_record("two", ["zeta"], ["eta"]),
        make_record("three", ["theta"], ["iota"]),
    ]

    pairs = build_randomized_pairs(records, 42)

    assert len(pairs) == len(records)
    assert all(
        source["annotation_id"] != target["annotation_id"]
        for source, target in pairs
    )
