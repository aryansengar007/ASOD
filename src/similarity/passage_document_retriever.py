import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
from typing import Sequence

import numpy as np
from scipy.sparse import load_npz, save_npz
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

from src.similarity.passage_score_aggregation import update_parent_max_scores


def _csr_memory_bytes(matrix) -> int:
    return matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes


def _current_process_rss_bytes() -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD,
        )
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        process = kernel32.GetCurrentProcess()
        success = psapi.GetProcessMemoryInfo(
            process,
            ctypes.byref(counters),
            counters.cb,
        )
        if not success:
            raise ctypes.WinError(ctypes.get_last_error())
        return int(counters.WorkingSetSize)

    if os.path.isfile("/proc/self/statm"):
        with open("/proc/self/statm", "r", encoding="ascii") as file:
            resident_pages = int(file.read().split()[1])
        return resident_pages * os.sysconf("SC_PAGE_SIZE")

    raise OSError("Process RSS sampling is unsupported on this platform.")


class _ProcessRssSampler:
    def __init__(self, interval_seconds: float = 0.05):
        self.interval_seconds = interval_seconds
        self.peak_bytes = 0
        self.error = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        try:
            while not self._stop.is_set():
                self.peak_bytes = max(
                    self.peak_bytes,
                    _current_process_rss_bytes(),
                )
                self._stop.wait(self.interval_seconds)
        except Exception as exc:
            self.error = exc
            self._stop.set()

    def __enter__(self):
        self.peak_bytes = _current_process_rss_bytes()
        self._thread.start()
        return self

    def __exit__(self, exc_type, _exc_value, _traceback):
        self._stop.set()
        self._thread.join()
        if self.error is not None and exc_type is None:
            raise RuntimeError("Could not sample process RSS.") from self.error
        if self.error is None:
            self.peak_bytes = max(
                self.peak_bytes,
                _current_process_rss_bytes(),
            )


_CHECKPOINT_SCHEMA_VERSION = 1


def _update_hash_with_bytes(hasher, value: bytes) -> None:
    hasher.update(len(value).to_bytes(8, "little"))
    hasher.update(value)


def _query_fingerprint(passages: Sequence[str], owners: np.ndarray, target_count: int) -> str:
    hasher = hashlib.sha256()
    hasher.update(str(target_count).encode("ascii"))
    for passage in passages:
        _update_hash_with_bytes(hasher, passage.encode("utf-8"))
    _update_hash_with_bytes(hasher, np.asarray(owners, dtype=np.int64).tobytes())
    return hasher.hexdigest()


def _index_fingerprint(retriever: "PassageDocumentRetriever") -> str:
    """Fingerprint stable index metadata and chunk file identities without rereading 3.7 GB."""
    hasher = hashlib.sha256()
    for path in (
        retriever.passage_manifest_path,
        retriever.documents_path,
        retriever.idf_path,
        retriever.codes_path,
    ):
        _update_hash_with_bytes(hasher, path.name.encode("utf-8"))
        if path == retriever.codes_path:
            _update_hash_with_bytes(hasher, np.asarray(retriever.parent_codes).tobytes())
        elif path == retriever.idf_path:
            _update_hash_with_bytes(hasher, np.asarray(retriever.idf).tobytes())
        else:
            _update_hash_with_bytes(hasher, path.read_bytes())

    for chunk_number in range(retriever.chunk_count):
        chunk_path = retriever.retriever_dir / f"reference_{chunk_number:04d}.npz"
        stat = chunk_path.stat()
        _update_hash_with_bytes(
            hasher,
            f"{chunk_path.name}:{stat.st_size}:{stat.st_mtime_ns}".encode("utf-8"),
        )
    return hasher.hexdigest()


def _save_retrieval_checkpoint(
    checkpoint_path: Path,
    parent_scores: np.ndarray,
    next_chunk: int,
    query_fingerprint: str,
    index_fingerprint: str,
) -> None:
    checkpoint_path = Path(checkpoint_path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "schema_version": _CHECKPOINT_SCHEMA_VERSION,
        "next_chunk": int(next_chunk),
        "query_fingerprint": query_fingerprint,
        "index_fingerprint": index_fingerprint,
        "score_shape": list(parent_scores.shape),
        "score_dtype": str(parent_scores.dtype),
    }
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{checkpoint_path.name}.",
            suffix=".tmp",
            dir=checkpoint_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            np.savez(
                temporary_file,
                parent_scores=parent_scores,
                metadata=np.asarray(json.dumps(metadata)),
            )
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, checkpoint_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _load_retrieval_checkpoint(
    checkpoint_path: Path,
    expected_shape: tuple[int, int],
    query_fingerprint: str,
    index_fingerprint: str,
    chunk_count: int,
) -> tuple[np.ndarray, int]:
    try:
        with np.load(Path(checkpoint_path), allow_pickle=False) as checkpoint:
            scores = checkpoint["parent_scores"]
            metadata = json.loads(str(checkpoint["metadata"].item()))
    except Exception as exc:
        raise ValueError(f"Could not read retrieval checkpoint: {checkpoint_path}") from exc

    if metadata.get("schema_version") != _CHECKPOINT_SCHEMA_VERSION:
        raise ValueError("Unsupported retrieval checkpoint schema version.")
    if metadata.get("query_fingerprint") != query_fingerprint:
        raise ValueError("Checkpoint query fingerprint does not match this evaluation.")
    if metadata.get("index_fingerprint") != index_fingerprint:
        raise ValueError("Checkpoint index fingerprint does not match the current index.")
    if tuple(metadata.get("score_shape", ())) != expected_shape or scores.shape != expected_shape:
        raise ValueError("Checkpoint parent-score matrix has an unexpected shape.")
    if metadata.get("score_dtype") != "float32" or scores.dtype != np.float32:
        raise ValueError("Checkpoint parent-score matrix must use float32.")
    if not np.isfinite(scores).all() or np.any(scores < 0) or np.any(scores > 1):
        raise ValueError("Checkpoint parent-score matrix contains invalid values.")

    next_chunk = metadata.get("next_chunk")
    if not isinstance(next_chunk, int) or isinstance(next_chunk, bool):
        raise ValueError("Checkpoint next_chunk value is invalid.")
    if not 0 <= next_chunk <= chunk_count:
        raise ValueError("Checkpoint next_chunk is outside the index.")
    return scores.copy(), next_chunk


class PassageDocumentRetriever:
    """
    Retrieve parent source documents using passage-level TF-IDF.

    Each reference document receives the maximum similarity score
    among its indexed passages.

    Does not load the large StreamingTfidfRetriever manifest.
    """

    CHUNK_SIZE = 128

    def __init__(self, index_dir: Path):
        self.index_dir = Path(index_dir)

        self.retriever_dir = self.index_dir / "retriever"
        self.parent_map_dir = self.index_dir / "parent_map"

        self.passage_manifest_path = self.index_dir / "passage_manifest.json"
        self.idf_path = self.retriever_dir / "idf.npy"

        self.codes_path = self.parent_map_dir / "reference_parent_codes.npy"
        self.documents_path = self.parent_map_dir / "reference_parent_documents.json"

        required_files = [
            self.passage_manifest_path,
            self.idf_path,
            self.codes_path,
            self.documents_path,
        ]

        for path in required_files:
            if not path.is_file():
                raise FileNotFoundError(path)

        with self.passage_manifest_path.open("r", encoding="utf-8") as file:
            self.manifest = json.load(file)

        with self.documents_path.open("r", encoding="utf-8") as file:
            parent_data = json.load(file)

        self.reference_count = self.manifest["reference_passage_count"]

        self.document_count = self.manifest["reference_document_count"]

        self.documents = parent_data["documents"]

        if len(self.documents) != self.document_count:
            raise ValueError("Parent document count does not match passage manifest.")

        if parent_data["reference_passage_count"] != self.reference_count:
            raise ValueError(
                "Parent map passage count does not match passage manifest."
            )

        if len(set(self.documents)) != len(self.documents):
            raise ValueError("Duplicate parent document IDs.")

        self.parent_codes = np.load(
            self.codes_path,
            mmap_mode="r",
        )

        if self.parent_codes.shape != (self.reference_count,):
            raise ValueError("Invalid parent-code array shape.")

        if self.parent_codes.dtype != np.uint32:
            raise ValueError("Parent-code array must use uint32.")

        self.idf = np.load(self.idf_path)

        if self.idf.ndim != 1:
            raise ValueError("Invalid IDF dimensions.")

        if not np.all(np.isfinite(self.idf)):
            raise ValueError("IDF contains non-finite values.")

        if np.any(self.idf <= 0):
            raise ValueError("IDF contains non-positive values.")

        self.n_features = len(self.idf)

        self.vectorizer = HashingVectorizer(
            n_features=self.n_features,
            analyzer="word",
            ngram_range=(1, 2),
            alternate_sign=False,
            norm=None,
            lowercase=False,
            strip_accents="unicode",
            dtype=np.float32,
        )

        self.chunk_count = (
            self.reference_count + self.CHUNK_SIZE - 1
        ) // self.CHUNK_SIZE

        self._validate_chunk_boundaries()

    def _validate_chunk_boundaries(self):
        """Check the first and final expected chunk files."""

        first_chunk = self.retriever_dir / "reference_0000.npz"

        last_chunk = self.retriever_dir / f"reference_{self.chunk_count - 1:04d}.npz"

        if not first_chunk.is_file():
            raise FileNotFoundError(first_chunk)

        if not last_chunk.is_file():
            raise FileNotFoundError(last_chunk)

    def retrieve(
        self,
        query_text: str,
        top_k: int = 10,
        progress: bool = True,
    ) -> list[dict]:
        """
        Retrieve parent documents for one normalized query passage.

        Query text must use normalize_for_similarity() preprocessing.

        Parent score = maximum cosine similarity across its passages.
        """

        if not isinstance(query_text, str) or not query_text.strip():
            raise ValueError("Query text must be non-empty.")

        if not isinstance(top_k, int) or isinstance(top_k, bool):
            raise ValueError("top_k must be an integer.")

        if top_k < 1:
            raise ValueError("top_k must be positive.")

        query_matrix = self.vectorizer.transform([query_text])
        query_matrix = query_matrix.multiply(self.idf).tocsr()

        query_matrix = normalize(
            query_matrix,
            norm="l2",
            copy=False,
        )

        if query_matrix.nnz == 0:
            return []

        parent_scores = np.zeros(
            self.document_count,
            dtype=np.float32,
        )

        passage_position = 0

        for chunk_number in range(self.chunk_count):
            filename = f"reference_{chunk_number:04d}.npz"

            chunk_path = self.retriever_dir / filename

            reference_matrix = load_npz(chunk_path).tocsr()

            expected_rows = min(
                self.CHUNK_SIZE,
                self.reference_count - passage_position,
            )

            if reference_matrix.shape != (
                expected_rows,
                self.n_features,
            ):
                raise ValueError(
                    f"Unexpected matrix shape in {filename}: "
                    f"{reference_matrix.shape}"
                )

            end_position = passage_position + expected_rows

            parent_codes = self.parent_codes[passage_position:end_position]

            if (
                int(parent_codes.min()) < 0
                or int(parent_codes.max()) >= self.document_count
            ):
                raise ValueError(f"Invalid parent code in {filename}")

            similarities = (query_matrix @ reference_matrix.T).toarray().ravel()

            np.clip(
                similarities,
                0.0,
                1.0,
                out=similarities,
            )

            np.maximum.at(
                parent_scores,
                parent_codes,
                similarities,
            )

            passage_position = end_position

            del reference_matrix
            del similarities
            del parent_codes

            if progress and (
                (chunk_number + 1) % 1000 == 0 or chunk_number + 1 == self.chunk_count
            ):
                print(
                    f"Passage chunks scanned: "
                    f"{chunk_number + 1:,}/{self.chunk_count:,}"
                )

        if passage_position != self.reference_count:
            raise ValueError("Scanned passage count does not match manifest.")

        matching_codes = np.flatnonzero(parent_scores > 0)

        ranked_codes = sorted(
            matching_codes.tolist(),
            key=lambda code: (
                -float(parent_scores[code]),
                self.documents[code],
            ),
        )

        return [
            {
                "document_id": self.documents[code],
                "similarity_score": float(parent_scores[code]),
            }
            for code in ranked_codes[:top_k]
        ]

    def retrieve_many(
        self,
        query_texts: list[str],
        top_k: int = 100,
        progress: bool = True,
        max_query_matrix_bytes: int = 2 * 1024**3,
    ) -> list[list[dict]]:
        """
        Retrieve parent documents for multiple normalized query passages.

        Scans each reference chunk once for the entire query collection.
        Parent score = maximum cosine similarity across its passages.

        Returns one ranked result list per query, in input order.
        """

        if not isinstance(query_texts, (list, tuple)):
            raise ValueError("query_texts must be a list or tuple.")

        if not query_texts:
            return []

        if any(not isinstance(text, str) or not text.strip() for text in query_texts):
            raise ValueError("Every query must be a non-empty string.")

        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        if (
            not isinstance(max_query_matrix_bytes, int)
            or isinstance(max_query_matrix_bytes, bool)
            or max_query_matrix_bytes < 1
        ):
            raise ValueError("max_query_matrix_bytes must be positive.")

        query_count = len(query_texts)

        # Transform all queries together so the reference index
        # only needs to be scanned once.
        query_matrix = self.vectorizer.transform(query_texts).tocsr()

        # Apply IDF in-place to avoid creating a second sparse matrix.
        query_matrix.data *= self.idf[query_matrix.indices]

        query_matrix = normalize(
            query_matrix,
            norm="l2",
            copy=False,
        )

        query_matrix_bytes = (
            query_matrix.data.nbytes
            + query_matrix.indices.nbytes
            + query_matrix.indptr.nbytes
        )

        print(f"Queries: {query_count:,}")
        print(f"Query matrix non-zero entries: {query_matrix.nnz:,}")
        print(f"Query matrix memory: " f"{query_matrix_bytes / (1024 ** 2):,.2f} MiB")

        if query_matrix_bytes > max_query_matrix_bytes:
            raise MemoryError(
                "Query matrix exceeds the configured memory limit. "
                "No reference chunks have been scanned."
            )

        # Rows = queries; columns = parent reference documents.
        parent_scores = np.zeros(
            (query_count, self.document_count),
            dtype=np.float32,
        )

        query_rows = np.arange(query_count)[:, None]

        passage_position = 0

        for chunk_number in range(self.chunk_count):
            filename = f"reference_{chunk_number:04d}.npz"
            chunk_path = self.retriever_dir / filename

            reference_matrix = load_npz(chunk_path).tocsr()

            expected_rows = min(
                self.CHUNK_SIZE,
                self.reference_count - passage_position,
            )

            if reference_matrix.shape != (
                expected_rows,
                self.n_features,
            ):
                raise ValueError(
                    f"Unexpected matrix shape in {filename}: "
                    f"{reference_matrix.shape}"
                )

            end_position = passage_position + expected_rows

            parent_codes = self.parent_codes[passage_position:end_position]

            if (
                int(parent_codes.min()) < 0
                or int(parent_codes.max()) >= self.document_count
            ):
                raise ValueError(f"Invalid parent code in {filename}")

            # Similarity matrix: query_count x passages_in_chunk.
            similarities = (query_matrix @ reference_matrix.T).toarray()

            np.clip(
                similarities,
                0.0,
                1.0,
                out=similarities,
            )

            # Aggregate maximum passage score for each parent.
            np.maximum.at(
                parent_scores,
                (query_rows, parent_codes[None, :]),
                similarities,
            )

            passage_position = end_position

            del reference_matrix
            del similarities
            del parent_codes

            if progress and (
                (chunk_number + 1) % 1000 == 0 or chunk_number + 1 == self.chunk_count
            ):
                print(
                    f"Passage chunks scanned: "
                    f"{chunk_number + 1:,}/{self.chunk_count:,}"
                )

        if passage_position != self.reference_count:
            raise ValueError("Scanned passage count does not match manifest.")

        # Rank each query independently, preserving deterministic
        # document-ID tie-breaking.
        all_results = []

        for scores in parent_scores:
            matching_codes = np.flatnonzero(scores > 0)

            ranked_codes = sorted(
                matching_codes.tolist(),
                key=lambda code: (
                    -float(scores[code]),
                    self.documents[code],
                ),
            )

            all_results.append(
                [
                    {
                        "document_id": self.documents[code],
                        "similarity_score": float(scores[code]),
                    }
                    for code in ranked_codes[:top_k]
                ]
            )

        return all_results

    def retrieve_passages(
        self,
        query_passages: Sequence[str],
        query_owner: Sequence[int],
        target_count: int,
        top_k: int = 100,
        query_batch_size: int = 32,
        max_query_matrix_bytes: int = 256 * 1024**2,
        max_query_batch_bytes: int = 64 * 1024**2,
        max_similarity_bytes: int = 64 * 1024**2,
        max_reference_chunk_bytes: int = 512 * 1024**2,
        max_parent_scores_bytes: int = 256 * 1024**2,
        max_query_cache_read_bytes: int = 1024**4,
        cache_directory: Path | None = None,
        progress: bool = True,
        checkpoint_path: Path | None = None,
        checkpoint_every_chunks: int = 100,
    ) -> tuple[list[list[dict]], dict]:
        """
        Rank reference documents by the maximum query/reference passage score.

        Query passages are vectorized once in bounded batches. Their CSR
        matrices are retained in memory when their combined size fits the
        configured limit; otherwise, an uncompressed temporary disk cache is
        read for each reference chunk.
        """
        if not isinstance(target_count, int) or isinstance(target_count, bool) or target_count < 1:
            raise ValueError("target_count must be a positive integer.")
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")
        if (
            not isinstance(query_batch_size, int)
            or isinstance(query_batch_size, bool)
            or query_batch_size < 1
        ):
            raise ValueError("query_batch_size must be a positive integer.")

        limits = {
            "max_query_matrix_bytes": max_query_matrix_bytes,
            "max_query_batch_bytes": max_query_batch_bytes,
            "max_similarity_bytes": max_similarity_bytes,
            "max_reference_chunk_bytes": max_reference_chunk_bytes,
            "max_parent_scores_bytes": max_parent_scores_bytes,
            "max_query_cache_read_bytes": max_query_cache_read_bytes,
        }
        for name, value in limits.items():
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be a positive integer.")
        if (
            not isinstance(checkpoint_every_chunks, int)
            or isinstance(checkpoint_every_chunks, bool)
            or checkpoint_every_chunks < 1
        ):
            raise ValueError("checkpoint_every_chunks must be a positive integer.")
        if checkpoint_path is not None:
            checkpoint_path = Path(checkpoint_path)

        passages = list(query_passages)
        owners = np.asarray(query_owner)
        if owners.ndim != 1 or (
            owners.size and not np.issubdtype(owners.dtype, np.integer)
        ):
            raise ValueError("query_owner must be a one-dimensional integer sequence.")
        if len(passages) != owners.size:
            raise ValueError("query_owner must contain one index per query passage.")
        if any(not isinstance(text, str) or not text.strip() for text in passages):
            raise ValueError("Every query passage must be a non-empty string.")
        if owners.size and (owners.min() < 0 or owners.max() >= target_count):
            raise ValueError("query_owner contains an index outside target_count.")
        if not isinstance(self.idf, np.ndarray):
            raise RuntimeError("The retriever IDF array is unavailable.")

        parent_score_bytes = target_count * self.document_count * np.dtype(np.float32).itemsize
        if parent_score_bytes > max_parent_scores_bytes:
            raise MemoryError(
                "Parent-score matrix exceeds max_parent_scores_bytes "
                "before allocation."
            )

        checkpoint_query_fingerprint = None
        checkpoint_index_fingerprint = None
        start_chunk = 0
        if checkpoint_path is not None and passages:
            checkpoint_query_fingerprint = _query_fingerprint(
                passages, owners, target_count
            )
            checkpoint_index_fingerprint = _index_fingerprint(self)
            if checkpoint_path.is_file():
                parent_scores, start_chunk = _load_retrieval_checkpoint(
                    checkpoint_path,
                    (target_count, self.document_count),
                    checkpoint_query_fingerprint,
                    checkpoint_index_fingerprint,
                    self.chunk_count,
                )
            else:
                parent_scores = np.zeros(
                    (target_count, self.document_count), dtype=np.float32
                )
        else:
            parent_scores = np.zeros(
                (target_count, self.document_count), dtype=np.float32
            )

        if not np.isfinite(parent_scores).all():
            raise ValueError("parent_scores contains non-finite values")

        query_batch_count = (len(passages) + query_batch_size - 1) // query_batch_size
        stats = {
            "target_count": target_count,
            "total_query_passages": len(passages),
            "query_batch_size": query_batch_size,
            "query_batches": query_batch_count,
            "query_passages_vectorized": 0,
            "query_batch_chunk_operations": 0,
            "reference_chunks_loaded": 0,
            "checkpoint_enabled": checkpoint_path is not None,
            "checkpoint_resumed_from_chunk": start_chunk,
            "checkpoint_every_chunks": checkpoint_every_chunks if checkpoint_path is not None else None,
            "checkpoint_last_saved_chunk": start_chunk if checkpoint_path is not None and start_chunk else None,
            "reference_passages_processed": query_batch_count * self.reference_count,
            "theoretical_query_reference_pairs": len(passages) * self.reference_count,
            "query_cache_mode": "empty" if not passages else None,
            "query_csr_bytes": 0,
            "query_cache_disk_bytes": 0,
            "estimated_query_cache_read_bytes": 0,
            "actual_query_cache_read_bytes": 0,
            "parent_score_bytes": parent_score_bytes,
            "reference_chunk_peak_bytes": 0,
            "similarity_result_peak_bytes": 0,
            "vectorization_seconds": 0.0,
            "query_cache_write_seconds": 0.0,
            "query_cache_read_seconds": 0.0,
            "reference_chunk_load_seconds": 0.0,
            "multiplication_seconds": 0.0,
            "aggregation_seconds": 0.0,
            "total_wall_seconds": 0.0,
            "peak_rss_bytes": 0,
            "similarity_nonzero_entries": 0,
            "throughput_theoretical_query_reference_pairs_per_second": 0.0,
        }
        started = time.perf_counter()

        if not passages:
            stats["total_wall_seconds"] = time.perf_counter() - started
            return [[] for _ in range(target_count)], stats

        cache_parent = Path(cache_directory) if cache_directory is not None else None
        if cache_parent is not None and not cache_parent.is_dir():
            raise FileNotFoundError(f"Query cache directory does not exist: {cache_parent}")

        with _ProcessRssSampler() as rss_sampler:
            with tempfile.TemporaryDirectory(
                prefix="asod-pan-query-cache-",
                dir=cache_parent,
            ) as cache_dir_text:
                cache_dir = Path(cache_dir_text)
                batch_paths = []
                query_cache_bytes = 0

                for batch_number, start in enumerate(
                    range(0, len(passages), query_batch_size)
                ):
                    end = min(start + query_batch_size, len(passages))
                    vector_started = time.perf_counter()
                    analyzer = self.vectorizer.build_analyzer()
                    upper_nnz = sum(
                        min(len(analyzer(text)), self.n_features)
                        for text in passages[start:end]
                    )
                    upper_batch_bytes = (
                        upper_nnz
                        * (
                            np.dtype(np.float32).itemsize
                            + np.dtype(np.int32).itemsize
                        )
                        + (end - start + 1) * np.dtype(np.int32).itemsize
                    )
                    if upper_batch_bytes > max_query_batch_bytes:
                        raise MemoryError(
                            f"Query batch {batch_number} could require up to "
                            f"{upper_batch_bytes} CSR bytes, exceeding "
                            "max_query_batch_bytes before vectorization."
                        )
                    query_matrix = self.vectorizer.transform(passages[start:end]).tocsr()
                    query_matrix.data *= self.idf[query_matrix.indices]
                    query_matrix = normalize(query_matrix, norm="l2", copy=False)
                    stats["vectorization_seconds"] += time.perf_counter() - vector_started

                    batch_bytes = _csr_memory_bytes(query_matrix)
                    if batch_bytes > max_query_batch_bytes:
                        raise MemoryError(
                            f"Query batch {batch_number} uses {batch_bytes} bytes, "
                            "exceeding max_query_batch_bytes."
                        )

                    cache_path = cache_dir / f"query_{batch_number:06d}.npz"
                    write_started = time.perf_counter()
                    save_npz(cache_path, query_matrix, compressed=False)
                    stats["query_cache_write_seconds"] += (
                        time.perf_counter() - write_started
                    )

                    query_cache_bytes += batch_bytes
                    batch_paths.append((cache_path, start, end, batch_bytes))
                    stats["query_passages_vectorized"] += end - start
                    del query_matrix

                stats["query_csr_bytes"] = query_cache_bytes
                stats["query_cache_disk_bytes"] = sum(
                    path.stat().st_size for path, _, _, _ in batch_paths
                )

                if query_cache_bytes <= max_query_matrix_bytes:
                    stats["query_cache_mode"] = "memory"
                    in_memory_batches = []
                    for cache_path, start, end, _ in batch_paths:
                        read_started = time.perf_counter()
                        in_memory_batches.append(
                            (load_npz(cache_path).tocsr(), start, end)
                        )
                        stats["query_cache_read_seconds"] += (
                            time.perf_counter() - read_started
                        )
                        stats["actual_query_cache_read_bytes"] += cache_path.stat().st_size
                    stats["estimated_query_cache_read_bytes"] = (
                        stats["actual_query_cache_read_bytes"]
                    )
                else:
                    stats["query_cache_mode"] = "disk"
                    estimated_reads = stats["query_cache_disk_bytes"] * self.chunk_count
                    stats["estimated_query_cache_read_bytes"] = estimated_reads
                    if estimated_reads > max_query_cache_read_bytes:
                        raise MemoryError(
                            "Repeated query-cache reads exceed "
                            "max_query_cache_read_bytes; no reference chunks "
                            "have been scanned."
                        )
                    in_memory_batches = None

                passage_position = min(start_chunk * self.CHUNK_SIZE, self.reference_count)
                for chunk_number in range(start_chunk, self.chunk_count):
                    filename = f"reference_{chunk_number:04d}.npz"
                    chunk_path = self.retriever_dir / filename
                    load_started = time.perf_counter()
                    reference_matrix = load_npz(chunk_path).tocsr()
                    stats["reference_chunk_load_seconds"] += (
                        time.perf_counter() - load_started
                    )
                    stats["reference_chunks_loaded"] += 1

                    expected_rows = min(
                        self.CHUNK_SIZE,
                        self.reference_count - passage_position,
                    )
                    if reference_matrix.shape != (expected_rows, self.n_features):
                        raise ValueError(
                            f"Unexpected matrix shape in {filename}: "
                            f"{reference_matrix.shape}"
                        )

                    reference_chunk_bytes = _csr_memory_bytes(reference_matrix)
                    stats["reference_chunk_peak_bytes"] = max(
                        stats["reference_chunk_peak_bytes"],
                        reference_chunk_bytes,
                    )
                    if reference_chunk_bytes > max_reference_chunk_bytes:
                        raise MemoryError(
                            f"Reference chunk {filename} uses {reference_chunk_bytes} "
                            "bytes, exceeding max_reference_chunk_bytes."
                        )

                    end_position = passage_position + expected_rows
                    reference_parent_codes = self.parent_codes[
                        passage_position:end_position
                    ]
                    if reference_parent_codes.size != expected_rows or (
                        int(reference_parent_codes.min()) < 0
                        or int(reference_parent_codes.max()) >= self.document_count
                    ):
                        raise ValueError(f"Invalid parent codes in {filename}")

                    for batch_number, batch_info in enumerate(batch_paths):
                        if in_memory_batches is None:
                            cache_path, start, end, _ = batch_info
                            read_started = time.perf_counter()
                            query_matrix = load_npz(cache_path).tocsr()
                            stats["query_cache_read_seconds"] += (
                                time.perf_counter() - read_started
                            )
                            stats["actual_query_cache_read_bytes"] += (
                                cache_path.stat().st_size
                            )
                        else:
                            query_matrix, start, end = in_memory_batches[batch_number]

                        possible_result_bytes = (
                            query_matrix.shape[0]
                            * expected_rows
                            * (
                                np.dtype(np.float32).itemsize
                                + np.dtype(np.int32).itemsize
                            )
                            + (query_matrix.shape[0] + 1) * np.dtype(np.int32).itemsize
                        )
                        if possible_result_bytes > max_similarity_bytes:
                            raise MemoryError(
                                "The bounded similarity-result upper estimate "
                                "exceeds max_similarity_bytes before multiplication."
                            )

                        multiplication_started = time.perf_counter()
                        similarities = (query_matrix @ reference_matrix.T).tocsr()
                        stats["multiplication_seconds"] += (
                            time.perf_counter() - multiplication_started
                        )
                        stats["query_batch_chunk_operations"] += 1

                        similarity_bytes = _csr_memory_bytes(similarities)
                        stats["similarity_result_peak_bytes"] = max(
                            stats["similarity_result_peak_bytes"],
                            similarity_bytes,
                        )
                        if similarity_bytes > max_similarity_bytes:
                            raise MemoryError(
                                "Sparse similarity result exceeds "
                                "max_similarity_bytes after multiplication."
                            )
                        stats["similarity_nonzero_entries"] += similarities.nnz

                        aggregate_started = time.perf_counter()
                        update_parent_max_scores(
                            parent_scores,
                            owners[start:end],
                            similarities,
                            reference_parent_codes,
                            validate_parent_scores=False,
                        )
                        stats["aggregation_seconds"] += (
                            time.perf_counter() - aggregate_started
                        )

                        del similarities
                        if in_memory_batches is None:
                            del query_matrix

                    passage_position = end_position
                    del reference_matrix
                    del reference_parent_codes

                    completed_chunks = chunk_number + 1
                    if checkpoint_path is not None and (
                        completed_chunks % checkpoint_every_chunks == 0
                        or completed_chunks == self.chunk_count
                    ):
                        _save_retrieval_checkpoint(
                            checkpoint_path,
                            parent_scores,
                            completed_chunks,
                            checkpoint_query_fingerprint,
                            checkpoint_index_fingerprint,
                        )
                        stats["checkpoint_last_saved_chunk"] = completed_chunks

                    if progress and (
                        (chunk_number + 1) % 1000 == 0
                        or chunk_number + 1 == self.chunk_count
                    ):
                        print(
                            f"Reference chunks loaded: "
                            f"{chunk_number + 1:,}/{self.chunk_count:,}"
                        )

                if passage_position != self.reference_count:
                    raise ValueError("Scanned passage count does not match manifest.")

                if in_memory_batches is not None:
                    del in_memory_batches

                results = []
                for target_scores in parent_scores:
                    matching_codes = np.flatnonzero(target_scores > 0)
                    ranked_codes = sorted(
                        matching_codes.tolist(),
                        key=lambda code: (
                            -float(target_scores[code]),
                            self.documents[code],
                        ),
                    )
                    results.append(
                        [
                            {
                                "document_id": self.documents[code],
                                "similarity_score": float(target_scores[code]),
                            }
                            for code in ranked_codes[:top_k]
                        ]
                    )

        stats["peak_rss_bytes"] = rss_sampler.peak_bytes

        stats["total_wall_seconds"] = time.perf_counter() - started
        if stats["total_wall_seconds"] > 0:
            stats["throughput_theoretical_query_reference_pairs_per_second"] = (
                stats["theoretical_query_reference_pairs"]
                / stats["total_wall_seconds"]
            )
        return results, stats

    def get_statistics(self) -> dict:
        return {
            "reference_passages": self.reference_count,
            "reference_documents": self.document_count,
            "feature_dimensions": self.n_features,
            "chunk_size": self.CHUNK_SIZE,
            "chunk_count": self.chunk_count,
            "index_directory": str(self.index_dir),
        }
