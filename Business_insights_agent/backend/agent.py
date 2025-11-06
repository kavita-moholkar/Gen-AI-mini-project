from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain_community.vectorstores import Chroma
import chromadb

from .config import get_llm, get_embeddings, CHROMA_DB_DIR

def build_agent():
    llm = get_llm()
    embeddings = get_embeddings()
    client = chromadb.PersistentClient(path=CHROMA_DB_DIR)

    try:
        client.get_collection("business_docs")
    except:
        return None

    vector_store = Chroma(
        client=client,
        collection_name="business_docs",
        embedding_function=embeddings
    )

    retriever = vector_store.as_retriever(search_kwargs={"k": 3})
    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True)

    return ConversationalRetrievalChain.from_llm(
        llm=llm,
        retriever=retriever,
        memory=memory
    )
