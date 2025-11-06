import chromadb
from sentence_transformers import SentenceTransformer
from ollama import Client
from typing import List, Dict

# ==================== CONFIGURATION ====================
DB_PERSIST_DIR = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\embeddings"
COLLECTION_NAME = "financial_knowledge"

# CRITICAL: Must match the model used in indexing!
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Retrieval parameters
TOP_K = 5  # Number of chunks to retrieve
MIN_SIMILARITY = 0.3  # Minimum similarity threshold (0-1)

# LLM parameters
LLM_MODEL = "mistral"

# ==================== INITIALIZATION ====================
print(" Loading embedding model...")
embed_model = SentenceTransformer(EMBEDDING_MODEL)

print(" Connecting to ChromaDB...")
client = chromadb.PersistentClient(path=DB_PERSIST_DIR)

try:
    collection = client.get_collection(COLLECTION_NAME)
    print(f" Connected to collection: {COLLECTION_NAME}")
    print(f"   Total documents: {collection.count()}")
except Exception as e:
    print(f"Error: Collection '{COLLECTION_NAME}' not found!")
    print(f"   Please run the indexing script first.")
    exit(1)

print(" Initializing Ollama client...")
ollama_client = Client()

# ==================== RETRIEVAL FUNCTIONS ====================
def retrieve_context(query: str, top_k: int = TOP_K) -> Dict:
    """
    Retrieve relevant chunks from ChromaDB using semantic search
    Returns: dict with documents, metadatas, and distances
    """
    # Generate query embedding
    query_embedding = embed_model.encode(query).tolist()
    
    # Search collection
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    
    return results

def format_context(results: Dict) -> str:
    """Format retrieved chunks into context string"""
    if not results['documents'][0]:
        return ""
    
    context_parts = []
    
    for i, (doc, metadata, distance) in enumerate(zip(
        results['documents'][0],
        results['metadatas'][0],
        results['distances'][0]
    )):
        # Calculate similarity score (lower distance = higher similarity)
        similarity = 1 - distance
        
        # Skip low-quality matches
        if similarity < MIN_SIMILARITY:
            continue
        
        source_type = metadata.get('source_type', 'unknown')
        source = metadata.get('source', 'unknown')
        
        if source_type == 'glossary':
            term = metadata.get('term', '')
            context_parts.append(f"[Glossary - {term}]: {doc}")
        else:
            chunk_idx = metadata.get('chunk_index', 0)
            context_parts.append(f"[Document: {source}, Chunk {chunk_idx}]: {doc}")
    
    return "\n\n".join(context_parts)

def format_sources(results: Dict) -> List[str]:
    """Extract unique sources from results"""
    sources = set()
    
    for metadata, distance in zip(results['metadatas'][0], results['distances'][0]):
        similarity = 1 - distance
        if similarity >= MIN_SIMILARITY:
            source_type = metadata.get('source_type', 'unknown')
            if source_type == 'glossary':
                sources.add(f"Glossary: {metadata.get('term', 'unknown')}")
            else:
                sources.add(f"Document: {metadata.get('source', 'unknown')}")
    
    return sorted(list(sources))

# ==================== GENERATION FUNCTIONS ====================
def generate_answer(query: str, context: str) -> str:
    """Generate answer using Ollama LLM"""
    
    if context.strip():
        # RAG mode: Use retrieved context
        prompt = f"""You are a knowledgeable finance assistant. Answer the question based on the provided context.

Context:
{context}

Question: {query}

Instructions:
- Answer concisely and accurately based on the context
- If the context doesn't contain enough information, say so
- Use specific details from the context when available
- If you're unsure, acknowledge uncertainty

Answer:"""
    else:
        # Fallback mode: Use general knowledge
        prompt = f"""You are a knowledgeable finance assistant. The user asked: "{query}"

No specific context was found in the knowledge base. Provide a helpful general answer based on your training, but mention that this is general knowledge and not from the specific documents."""
    
    try:
        response = ollama_client.chat(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful finance assistant. Provide accurate, concise answers."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )
        
        # Extract answer text
        if hasattr(response, 'message'):
            return response.message.content
        elif hasattr(response, 'content'):
            return response.content
        else:
            return str(response)
            
    except Exception as e:
        return f"Error generating answer: {e}"

# ==================== MAIN QUERY LOOP ====================
def main():
    print("\n" + "=" * 60)
    print(" Finance Q&A Assistant (RAG-powered)")
    print("=" * 60)
    print("Commands:")
    print("  • Type your question to get an answer")
    print("  • 'exit' or 'quit' to end")
    print("  • 'stats' to see system statistics")
    print("=" * 60)
    
    while True:
        print()
        query = input(" Your question: ").strip()
        
        if not query:
            continue
        
        if query.lower() in ['exit', 'quit', 'q']:
            print("\n Goodbye!")
            break
        
        if query.lower() == 'stats':
            print(f"\n System Statistics:")
            print(f"   • Total documents: {collection.count()}")
            print(f"   • Embedding model: {EMBEDDING_MODEL}")
            print(f"   • LLM model: {LLM_MODEL}")
            print(f"   • Retrieval top-k: {TOP_K}")
            print(f"   • Min similarity: {MIN_SIMILARITY}")
            continue
        
        print("\n Searching knowledge base...")
        
        # Retrieve relevant context
        results = retrieve_context(query, top_k=TOP_K)
        
        # Format context
        context = format_context(results)
        
        # Get sources
        sources = format_sources(results)
        
        if context:
            print(f" Found {len(sources)} relevant source(s)")
        else:
            print("  No relevant context found, using general knowledge")
        
        print("\n Generating answer...")
        
       # Generate answer
        answer = generate_answer(query, context)
        
        #Display answer
        print("\n" + "=" * 60)
        print(" Answer:")
        print("=" * 60)
        print(answer)
        
        # Display sources
        if sources:
            print("\n Sources:")
            for source in sources:
                print(f"   • {source}")
        
        print("=" * 60)

if __name__ == "__main__":
    main()