from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.ingestion import index_documents

APP = str(Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py")


def test_ui_loads_empty_without_errors():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("Upload a PDF" in i.value for i in at.info)


def test_ui_answers_question_in_retrieval_only_mode(sample_files):
    index_documents(sample_files)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.chat_input[0].set_value("What does the retriever do?").run()
    assert not at.exception, at.exception
    assert len(at.chat_message) >= 2
    assert any("No API key" in w.value for w in at.warning)
    assert any("Retrieval-only" in m.value for m in at.markdown)


def test_ui_auto_indexes_documents_folder(sample_files):
    from app import config
    for f in sample_files:
        (config.DOCUMENT_DIR / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("Ready" in s.value for s in at.success)
    assert at.chat_input[0].disabled is False
