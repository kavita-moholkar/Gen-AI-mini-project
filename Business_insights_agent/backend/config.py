from langchain_cohere import ChatCohere, CohereEmbeddings
import os

def get_llm():
    cohere_api_key = os.getenv("COHERE_API_KEY")
    if not cohere_api_key:
        raise ValueError("⚠ Please set COHERE_API_KEY")

    return ChatCohere(
        model="command-r-08-2024",
        cohere_api_key=cohere_api_key,
        temperature=0.4
    )

def get_embeddings():
    cohere_api_key = os.getenv("COHERE_API_KEY")
    if not cohere_api_key:
        raise ValueError("⚠ Please set COHERE_API_KEY")

    return CohereEmbeddings(
        model="embed-english-v3.0",   
        cohere_api_key=cohere_api_key
    )


CHROMA_DB_DIR = "chroma_db"


EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
