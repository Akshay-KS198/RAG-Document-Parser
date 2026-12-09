"""Simple Streamlit UI: upload documents -> ask questions. Everything else is automatic.

Run from the project root:  streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

# Streamlit puts app/ (not the project root) on sys.path, so add the root for `import app...`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app import config, llm, models, store
from app.ingestion import index_documents, ingest_directory
from app.rag import RAGApplication

st.set_page_config(page_title="Document Q&A", page_icon="📚")


@st.cache_resource(show_spinner="Starting up (the first run downloads the models)...")
def get_rag() -> RAGApplication:
    models.get_encoder()
    models.get_reranker()
    return RAGApplication()


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for i, s in enumerate(sources, 1):
            page = f", page {s['page']}" if s["page"] else ""
            st.markdown(f"**{i}. {s['source']}{page}**")
            st.caption(s["text"])


st.session_state.setdefault("messages", [])
st.session_state.setdefault("seen_uploads", set())

st.title("📚 Document Q&A")
st.caption("Upload a document, then ask anything about it.")

# 1) documents already sitting in the configured folder are indexed once per session, silently
if not st.session_state.get("folder_checked"):
    with st.spinner("Checking your documents folder..."):
        ingest_directory(config.DOCUMENT_DIR)
    st.session_state["folder_checked"] = True

# 2) new uploads are indexed automatically
uploads = st.file_uploader("Upload PDF, TXT or MD files", type=["pdf", "txt", "md"],
                           accept_multiple_files=True, label_visibility="collapsed")
fresh = [u for u in uploads or [] if (u.name, u.size) not in st.session_state.seen_uploads]
if fresh:
    paths = []
    upload_keys = []
    for upload in fresh:
        destination = config.UPLOAD_DIR / Path(upload.name).name
        destination.write_bytes(upload.getvalue())
        paths.append(destination)
        upload_keys.append((upload.name, upload.size, destination.name))
    with st.spinner("Reading your document..."):
        result = index_documents(paths)
    for name, size, destination_name in upload_keys:
        if destination_name not in result.files_failed:
            st.session_state.seen_uploads.add((name, size))
    for name, reason in result.files_failed.items():
        st.error(f"Could not index {name}: {reason}")

# 3) status
docs = store.list_documents()
if docs:
    left, right = st.columns([5, 1])
    left.success(f"Ready - {len(docs)} document(s): " + ", ".join(d["source"] for d in docs), icon="✅")
    if right.button("Clear"):
        store.clear_index()
        st.session_state.messages = []
        st.session_state.seen_uploads = set()
        st.rerun()
else:
    st.info("Upload a PDF or TXT file to get started.", icon="👆")

# 4) chat
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])
        render_sources(message.get("sources", []))

question = st.chat_input("Ask a question about your documents...", disabled=not docs)
if question:
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Thinking..."):
                result = get_rag().ask(question, top_k=config.RERANK_TOP_K, history=history)
            answer = result["answer"]
            st.write(answer)
            render_sources(result["sources"])
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "sources": result["sources"]})
        except Exception as exc:
            st.error(f"Something went wrong: {exc}")
