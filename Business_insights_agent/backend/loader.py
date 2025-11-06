import os
import pandas as pd
from typing import List
from langchain_core.documents import Document
from langchain_community.vectorstores import Chroma
from langchain.document_loaders import PyPDFLoader
import chromadb

from .config import get_embeddings, CHROMA_DB_DIR

def _csv_rows_to_documents(csv_path: str) -> list[Document]:
    """Convert a CSV file into row-level LangChain Documents."""
    df = pd.read_csv(csv_path)
    docs = []

    for _, row in df.iterrows():

        content = "\n".join([f"{col}: {row[col]}" for col in df.columns])
        docs.append(Document(page_content=content, metadata={"source": os.path.basename(csv_path)}))
    return docs

def _pdf_to_documents(pdf_path: str) -> list[Document]:
    """Load PDF pages as LangChain Documents."""
    loader = PyPDFLoader(pdf_path)
    return loader.load()

def collect_csv_frames(paths: List[str]) -> pd.DataFrame | None:
    """Merge all CSV files among given paths into a single DataFrame."""
    frames = []
    for p in paths:
        if p.lower().endswith(".csv"):
            try:
                frames.append(pd.read_csv(p))
            except Exception:
                pass
    if not frames:
        return None

    merged = pd.concat(frames, ignore_index=True)
    return merged

def load_and_index_files(paths: List[str], reset_collection: bool = True) -> None:
    """
    Ingest PDFs and CSVs and (re)index into a single Chroma collection.
    - reset_collection=True: delete/create 'business_docs' fresh
    - reset_collection=False: upsert (append) docs
    """
    embeddings = get_embeddings()
    client = chromadb.PersistentClient(path=CHROMA_DB_DIR)


    all_docs: list[Document] = []
    for p in paths:
        if p.lower().endswith(".pdf"):
            all_docs.extend(_pdf_to_documents(p))
        elif p.lower().endswith(".csv"):
            all_docs.extend(_csv_rows_to_documents(p))

    if not all_docs:
        return

 
    if reset_collection:
        try:
            client.delete_collection("business_docs")
        except Exception:
            pass

    vector_store = Chroma.from_documents(
        documents=all_docs,
        embedding=embeddings,
        client=client,
        collection_name="business_docs",
        persist_directory=CHROMA_DB_DIR
    )
    vector_store.persist()
