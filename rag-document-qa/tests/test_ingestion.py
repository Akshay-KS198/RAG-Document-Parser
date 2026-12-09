from app import store
from app.ingestion import index_documents


def test_index_then_skip_unchanged(sample_files):
    first = index_documents(sample_files)
    assert first.chunks_indexed > 0 and len(first.files_indexed) == 2
    second = index_documents(sample_files)
    assert second.chunks_indexed == 0 and len(second.files_skipped) == 2


def test_changed_file_replaces_old_chunks(sample_files):
    sample_files[1].write_text("Sourdough needs flour water and salt. " * 120, encoding="utf-8")
    index_documents(sample_files)
    before = store.chunk_count()
    assert before > 3
    sample_files[1].write_text("Completely different cooking content about pasta.\n", encoding="utf-8")
    result = index_documents(sample_files[1:])
    assert result.files_indexed == ["cooking.txt"]
    assert store.chunk_count() < before          # stale chunks removed, not accumulated
    docs = {d["source"]: d["chunks"] for d in store.list_documents()}
    assert docs["cooking.txt"] == 1


def test_duplicate_chunks_do_not_crash(tmp_path):
    f = tmp_path / "dup.txt"
    f.write_text("Same sentence repeated. " * 400, encoding="utf-8")
    assert index_documents([f]).chunks_indexed > 1


def test_bad_file_reported_not_raised(tmp_path):
    empty = tmp_path / "empty.txt"
    empty.write_text("   ", encoding="utf-8")
    result = index_documents([empty])
    assert "empty.txt" in result.files_failed


def test_clear_index(sample_files):
    index_documents(sample_files)
    store.clear_index()
    assert store.chunk_count() == 0
