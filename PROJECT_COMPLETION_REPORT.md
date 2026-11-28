# ASOD Project Completion Report

**Report date:** 27 November 2026

## Scope and scientific position

This report records implemented, experimentally verified, experimental, and planned work. ASOD identifies textual overlap evidence for human review. It does not prove plagiarism, authorship, intent, academic misconduct, or AI authorship.

## Final architecture

- **Frontend:** Plain HTML, CSS, and JavaScript served by FastAPI.
- **API:** FastAPI endpoints for health, comparison, frontend, privacy, terms, favicon, and static assets.
- **Upload workflow:** Multipart TXT/DOCX uploads are validated for count, size, filename, encoding, extraction, and readable text.
- **Extraction:** UTF-8 TXT decoding and `python-docx` extraction for paragraphs and tables.
- **Overlap engine:** Unicode NFKC/case-folded word tokens preserve original character offsets. `SequenceMatcher` provides exact sequences and groups nearby near-copy aligned blocks.
- **Pairing:** Every unique pair is compared once.
- **PAN retrieval:** The document-level and passage-level protocol-A feature-hashed TF-IDF indexes are separate from live upload comparison.
- **AI analysis:** No implementation is present.

## Implemented and verified

- TXT and DOCX extraction.
- 2–10 document upload limit and 10 MB per-file limit.
- Rejection of empty text, unsupported extensions, invalid encoding, NUL bytes, invalid DOCX, and PDF data disguised as TXT.
- Filename directory-component removal and control-character sanitization.
- Pairwise exact overlap and near-copy evidence.
- Original-character offsets in extracted text.
- Matching-block count and longest matching block.
- Duplicate-name warning and stale-results warning in the frontend.
- Loading, success, no-overlap, error, empty, and mobile states.
- Highlighted evidence passages.
- Health, frontend, privacy, terms, favicon, CSS, JavaScript, and SVG asset routes.
- PAN-PC-11 metadata and persisted TF-IDF retrieval.
- Passage-to-passage scoring, deterministic maximum aggregation to parent sources, bounded query batches, cache fallback, and runtime/RSS profiling.
- Randomized singleton-context experiment with fixed seed.

## Major detection decisions

### Unicode normalization

Tokens use NFKC normalization followed by `casefold()`. Offsets remain zero-based and exclusive-end positions into the original extracted text.

### Exact alignment

Exact evidence consists of contiguous token matches from `SequenceMatcher` with `autojunk=False`.

### Near-copy alignment

Near-copy evidence groups exact aligned blocks only when their gaps satisfy the existing `max_gap_tokens` constraint. A candidate must also meet the existing `min_match_tokens` constraint, contain at least one aligned block of two or more tokens, and have region similarity of at least 0.60. Similarity is the matched token count divided by the larger source/target region token count. The 60% threshold is experimental and has not been empirically calibrated against a representative real-world plagiarism dataset. Exact matching remains unchanged.

The acceptance rule is covered by synthetic unit regressions. Those tests do not establish improved real-world accuracy.

### Evidence not verdict

Near-copy results include `matching_block_count` and `longest_matching_block` as additional evidence fields. The API and frontend explicitly state that similarity is not proof of plagiarism.

## Retrieval methodology

The existing protocol-A index uses feature-hashed word 1-grams and 2-grams, 2^22 dimensions, sublinear term frequency, smoothed IDF, L2 normalization, and cosine ranking.

The fitting population consists of shared-reference documents and training suspicious documents only. Validation and test suspicious documents are excluded. The existing index was not rebuilt or overwritten.
Both PAN evaluators and the document-index verification script accept `--corpus-root` and `--index-dir`; current Windows paths remain defaults for compatibility.

### Document-level validation baseline

Validation targets: 832
Known-positive pairs: 2,638

| K | Target Recall | Pair Recall | MRR |
|---:|---:|---:|---:|
| 1 | 0.0673 | 0.0212 | 0.0673 |
| 5 | 0.0901 | 0.0284 | 0.0745 |
| 10 | 0.1034 | 0.0326 | 0.0762 |
| 20 | 0.1190 | 0.0383 | 0.0773 |
| 50 | 0.1526 | 0.0519 | 0.0783 |
| 100 | 0.1851 | 0.0713 | 0.0787 |

This reproduces the provided baseline. No precision, specificity, or accuracy claim is made because unannotated PAN-PC-11 documents are not confirmed negatives.

### Document-level index verification

- Reference documents: 7,990
- Feature dimensions: 4,194,304
- Reference chunks: 63
- Index size: 955.92 MiB
- Known reference self-match: rank 1, similarity 1.000000
- Runtime and peak memory: not instrumented in the final report

### Retrieval alternatives

The existing implementation and scripts support controlled TF-IDF variants. No alternative was retained because no change demonstrated a defensible validation improvement. Rebuilding the existing 955.92 MiB index was not necessary for this completion pass.

### Passage-level validation smoke

The separate persisted passage index was read without rebuilding or modifying it. The score for a target/source pair is the maximum cosine similarity across all of their query/reference passage pairs. Reference chunks are the outer loop, and the 62 smoke-test passages were vectorized exactly once in two batches.

The Stage A sample consisted of three validation targets and four known-positive pairs:

| K | Target Recall | Pair Recall | MRR |
|---:|---:|---:|---:|
| 1 | 0.3333 | 0.2500 | 0.3333 |
| 5 | 0.3333 | 0.5000 | 0.3333 |
| 10 | 0.3333 | 0.5000 | 0.3333 |
| 20 | 0.6667 | 0.7500 | 0.3556 |
| 50 | 0.6667 | 0.7500 | 0.3556 |
| 100 | 0.6667 | 0.7500 | 0.3556 |

These are smoke-sample observations only, not a full-validation estimate or benchmark result.

Measured retrieval profile (query batch size 32):

- Query passages vectorized: 62 once; batches: 2; cache mode: in-memory.
- Query CSR: 149,472 bytes; cache file data: 151,986 bytes; estimated and actual logical cache reads: 151,986 bytes.
- Reference chunks loaded: 16,943 once; reference passages processed across batches: 4,337,332.
- Query-batch/chunk multiplications: 33,886; theoretical query/reference passage pairs: 134,457,292; nonzero similarity entries: 132,614,304.
- Parent score matrix: 95,880 bytes; largest reference chunk CSR: 385,948 bytes; largest similarity-result CSR: 32,900 bytes.
- Chunk loading: 56.50 s; multiplication: 292.42 s; aggregation: 9.90 s; retriever-reported wall time: 360.08 s.
- Sampled process peak RSS: 254,885,888 bytes (about 243.1 MiB), sampled by the OS process-RSS sampler at 50 ms intervals.

The Stage A run preceded addition of the evaluator's separate end-to-end wall timer. Its reported 360.08 seconds is the retriever duration; target passage preparation and metric aggregation were not separately timed in that run.

All 832 positive validation targets were passage-segmented for a workload count: 144,870 query passages and 2,638 known-positive pairs. A later full-index pilot evaluated 20 validation targets (4,864 query passages) against all 16,943 reference chunks using batch size 512. It completed in 2,861.8 seconds (47 minutes 41.8 seconds). On those 20 targets, Target Recall@3 was 18/20 (0.90), Pair Recall@3 was 29/50 (0.58), and MRR@3 was 0.90. These are pilot results only; the sample is small and is not a full-validation result.

A linear extrapolation from that pilot's query-passage workload and elapsed time suggests approximately 23.7 hours for all 144,870 validation passages under comparable conditions. This is a rough planning estimate, not a measured runtime guarantee; system load, memory behavior, cache I/O, and workload composition may change the actual duration. Full validation and the reserved test split have not been run.

The validation selection includes only targets with at least one recorded positive source. Pair recall uses all known-positive pairs; target recall and MRR use the selected positive-target count as denominator. Unannotated documents are not treated as negatives. The builder's IDF fit uses shared-reference and training passages only; validation and test passages are excluded.

The cache-read safeguard remains configurable; the default maximum repeated disk-cache read budget is 1 TiB. The smoke run stayed in memory. Full-validation query-cache mode and I/O were not measured because full retrieval was not started.

Query passages are vectorized once per batch. If the combined CSR cache exceeds its in-memory threshold, the same saved CSR batches are reread from temporary disk files rather than re-vectorized. TemporaryDirectory cleanup runs on normal completion and Python exceptions, including KeyboardInterrupt; abrupt process termination or power loss can leave temporary cache directories behind. Zero-score sources are excluded, and score ties are broken by ascending source document ID.

The parent-score matrix has a pre-allocation byte limit. Query batches have a token-derived CSR upper-bound check before vectorization and an actual-size check afterward. Similarity CSR output has an upper-bound check before multiplication and an actual-size check afterward. The reference chunk limit is checked after loading/decompressing its NPZ file, so it is an observed-size guard rather than a pre-allocation cap.

## AI-text analysis status

**Research-pending / not implemented.**

No local AI-text detector was implemented or downloaded. Candidate datasets were assessed as described in `DATASET_ACQUISITION_REGISTER.md`. RAID is a candidate but has underlying-data and redistribution questions; PAN 2025 generative plagiarism is access restricted; PAN-PC-11 does not provide a defensible modern AI-authorship task.

No AI probability is exposed. Document similarity and AI authorship remain separate.

## Randomized singleton-context experiment

The verified experiment uses seed 42 and 1,000 annotation records. The retained sample produced 66,203 singleton matching-block comparisons.

- Actual singleton-context mean: 0.3866
- Randomized-context mean: 0.0707
- Randomized median: 0.0625
- Actual minus randomized mean: 0.3160

This result describes context similarity in the selected PAN-PC-11 sample. It is not a statistical significance result and is not proof of plagiarism.

## Test results

- Complete pytest suite: **95 passed in 1.68s** (27 November 2026; final run after all code changes).
- Focused passage retrieval tests: **25 passed in 1.06s**, including disk-cache fallback, one-time vectorization, global maxima across batches/chunks, pre-allocation memory guards, invalid mappings/shapes, zero-score exclusion, and cleanup after an exception.
- Manual token-alignment scenarios: all eight scripted cases passed.
- `compileall` for `src`, `tests`, and `benchmark/scripts`: passed.
- `pip check`: no broken requirements.
- FastAPI import: passed; 11 routes registered.
- `git diff --check`: passed; Git emitted only existing LF-to-CRLF working-copy warnings on four unrelated files.
- Existing document-level PAN index load, IDF validation, and known-reference self-match: passed (rank 1, score 1.000000).
- FastAPI route checks for workspace, legal pages, favicon, CSS, JavaScript, and SVG: HTTP 200; mixed DOCX/TXT upload comparison returned an exact match.
- Both evaluator `--help` commands and the index verification script `--help` exposed configurable corpus/index paths.
- Passage-level Stage A smoke: completed; full-split metrics were not run.
- The prior document-level validation baseline was not rerun during this completion pass.
- Full passage-level validation and the test split were not run; see the measured cost assessment above.

## Change scope and worktree notes

This report describes the current working tree, which contains modifications to documentation, frontend pages/assets, preprocessing and overlap code, passage retrieval/evaluation code, and tests. It also contains new untracked files, including `PROJECT_COMPLETION_REPORT.md`, `requirements.txt`, frontend assets, the passage score aggregation module, and additional tests/experiments. The exact file list is available from `git status --short`. These changes have not been committed or pushed. The PAN-PC-11 source corpus, annotations, and persisted retrieval indexes were not intentionally rebuilt or overwritten during the documented evaluation work. Files ignored by Git may also contain local changes; do not assume `git status` lists every local file.

## Browser verification

The integrated browser was used against a local Uvicorn instance during this completion pass. Verified:

- Exact TXT/TXT match rendering, extracted-text offsets, and evidence warning.
- Inserted-token near-copy rendering, matching-block count, longest block, coverage, and offsets.
- Workspace API health status and the privacy/terms routes.
- At a 390 px viewport, the HTML document had no horizontal overflow (375 px scroll width and client width).

This is a manual smoke check, not a repeatable repository browser-test suite. DOCX, invalid upload, oversized upload, 11-file selection, and cancellation behavior were not manually browser-tested in this pass; the automated tests cover the supported API cases.

## Security and input review

- Upload count and size are enforced by the API.
- Filename directory components and control characters are sanitized.
- Unsupported extensions and MIME-independent content signatures are rejected.
- TXT encoding is strict UTF-8.
- DOCX extraction is caught and converted to a controlled API error.
- Frontend dynamic values use DOM text construction rather than HTML interpolation.
- Character offsets refer to extracted text and are not claimed as original Word positions.

## Performance and resources

- Live pairwise comparison is in-memory and scales by the number of document pairs.
- The document-level PAN index occupies 955.92 MiB; the separate passage index is about 3,696.77 MiB on disk.
- The baseline validation retrieval used 832 targets and 2,638 known-positive relationships.
- The passage smoke test and 20-target full-index pilot sampled process RSS and wall-clock time. Full validation was not run; the later pilot gives a rough linear workload projection of about 23.7 hours, not a measured full-validation runtime.

## Remaining limitations

- No PDF extraction or OCR.
- No semantic or LLM-paraphrase detection.
- Near-copy alignment remains lexical and is sensitive to wording and tokenization.
- Reordered passages can be split or missed as continuous regions.
- Repeated/common tokens can produce misleading alignment evidence.
- PAN-PC-11 is an older corpus and does not establish modern student or LLM behavior.
- AI detection is intentionally absent.
- Browser automation is documented as manual-interactive, not a CI suite.

## Remaining research opportunities

- Character n-gram retrieval or hybrid lexical retrieval, evaluated only on validation and reserved test isolation.
- Passage-level candidate ranking and source-independent near-duplicate ranking.
- A licensed, leak-safe AI-detection pilot with domain/generator holdouts.
- PDF extraction if a specific requirement and dependency review justify it.
- Formal browser smoke-test automation with pinned Playwright dependencies and managed browser binaries.

## Launch commands

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --reload
```

Open http://127.0.0.1:8000.

## Mentor-demonstration readiness

**Ready for a local mentor demonstration**, with the following explicit boundaries:

- The overlap workstation is implemented and verified.
- Retrieval baseline and index verification are reproducible.
- AI detection is clearly absent and research-pending.
- Results are framed as evidence rather than misconduct determinations.
