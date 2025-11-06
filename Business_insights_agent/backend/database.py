import chromadb
from chromadb.config import Settings

def get_chroma_client(persist_dir):
    client = chromadb.Client(Settings(persist_directory=persist_dir))
    return client
