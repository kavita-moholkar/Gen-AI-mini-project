import os
import pandas as pd
import chromadb
from sentence_transformers import SentenceTransformer
from typing import List, Dict
import re

# ==================== CONFIGURATION ====================
CHUNKS_FOLDER = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\extracted_chunks"
GLOSSARY_FILE = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\glossary.csv" 
DB_PERSIST_DIR = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\embeddings"
COLLECTION_NAME = "financial_knowledge"   

# Embedding model - KEEP THIS CONSISTENT across indexing and querying!
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Chunking parameters
CHUNK_SIZE = 800  # characters
OVERLAP = 150     # characters

# ==================== INITIALIZATION ====================
print("🔧 Initializing embedding model...")
embed_model = SentenceTransformer(EMBEDDING_MODEL)

print("🔧 Initializing ChromaDB...")
client = chromadb.PersistentClient(path=DB_PERSIST_DIR)

# Delete old collection if exists (prevents duplicates)
try:
    client.delete_collection(COLLECTION_NAME)
    print("  Cleared old collection")
except:
    pass

# Create fresh collection
collection = client.create_collection(
    name=COLLECTION_NAME,
    metadata={"description": "Financial documents and glossary"}
)

# ==================== CHUNKING FUNCTIONS ====================
def clean_text(text: str) -> str:
    """Clean and normalize text"""
    # Remove multiple spaces
    text = re.sub(r'\s+', ' ', text)
    # Remove multiple newlines
    text = re.sub(r'\n+', '\n', text)
    return text.strip()

def chunk_by_sentences(text: str, chunk_size: int = 800, overlap: int = 150) -> List[str]:
    """
    Chunk text by sentences to preserve semantic meaning.
    Falls back to character-based if no sentence boundaries found.
    """
    text = clean_text(text)
    
    # Split by sentence boundaries
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    chunks = []
    current_chunk = ""
    
    for sentence in sentences:
        # If adding sentence doesn't exceed limit
        if len(current_chunk) + len(sentence) + 1 <= chunk_size:
            current_chunk += sentence + " "
        else:
            # Save current chunk if not empty
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
            
            # Start new chunk
            # If single sentence is too long, split it
            if len(sentence) > chunk_size:
                # Fall back to character-based chunking for long sentences
                for i in range(0, len(sentence), chunk_size - overlap):
                    chunks.append(sentence[i:i + chunk_size])
                current_chunk = ""
            else:
                current_chunk = sentence + " "
    
    # Add last chunk
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    # Add overlap between chunks
    if len(chunks) > 1:
        overlapped_chunks = []
        for i, chunk in enumerate(chunks):
            if i > 0:
                # Add end of previous chunk to beginning of current
                prev_end = chunks[i-1][-overlap:] if len(chunks[i-1]) > overlap else chunks[i-1]
                overlapped_chunks.append(prev_end + " " + chunk)
            else:
                overlapped_chunks.append(chunk)
        return overlapped_chunks
    
    return chunks

# ==================== INDEXING FUNCTIONS ====================
def index_documents(folder_path: str) -> int:
    """Index all text documents from folder"""
    doc_count = 0
    chunk_count = 0
    
    print("\n Indexing documents...")
    
    for subdir, dirs, files in os.walk(folder_path):
        for file in files:# Step 2: Loop through files
            if file.endswith(".txt"):
                file_path = os.path.join(subdir, file)
                
                try:
                    with open(file_path, "r", encoding="utf-8") as f: # Step 3: Read file content
                        content = f.read()
                    
                    if not content.strip():
                        print(f"    Skipped {file} (empty)")
                        continue
                    
                    # Create chunks
                    chunks = chunk_by_sentences(content, CHUNK_SIZE, OVERLAP)
                    
                    # Generate embeddings for all chunks
                    embeddings = embed_model.encode(chunks, show_progress_bar=False)
                    
                    # Prepare batch data
                    ids = [f"{file}_{i}" for i in range(len(chunks))]
                    metadatas = [
                        {
                            "source": file,
                            "source_type": "document",
                            "chunk_index": i,
                            "total_chunks": len(chunks)
                        }
                        for i in range(len(chunks))
                    ]
                    
                    # Add to collection
                    collection.add(
                        ids=ids,
                        documents=chunks,
                        embeddings=embeddings.tolist(),
                        metadatas=metadatas
                    )
                    
                    doc_count += 1 #Update counters

                    chunk_count += len(chunks)
                    print(f"    {file}: {len(chunks)} chunks")
                    
                except Exception as e:
                    print(f"   Error processing {file}: {e}")
    
    return doc_count, chunk_count

def index_glossary(glossary_path: str) -> int:
    """Index glossary terms"""
    print("\n Indexing glossary...")
    
    try:
        glossary_df = pd.read_csv(glossary_path)
        
        # Create glossary documents
        documents = []
        metadatas = []
        
        for idx, row in glossary_df.iterrows():
            # Format: "Term: Definition (Category)"
            doc = f"{row['term']}: {row['definition']}"
            if 'category' in row and pd.notna(row['category']):
                doc += f" (Category: {row['category']})"
            
            documents.append(doc)
            metadatas.append({
                "source": "glossary",
                "source_type": "glossary",
                "term": row['term'],
                "category": row.get('category', 'general')
            })
        
        # Generate embeddings
        embeddings = embed_model.encode(documents, show_progress_bar=True)
        
        # Add to collection
        ids = [f"glossary_{i}" for i in range(len(documents))]
        collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings.tolist(),
            metadatas=metadatas
        )
        
        print(f"   Added {len(documents)} glossary terms")
        return len(documents)
        
    except Exception as e:
        print(f"    Error processing glossary: {e}")
        return 0

# ==================== MAIN EXECUTION ====================
if __name__ == "__main__":
    print("=" * 60)
    print(" RAG Indexing Pipeline")
    print("=" * 60)
    
    # Index documents
    doc_count, chunk_count = index_documents(CHUNKS_FOLDER)
    
    # Index glossary
    glossary_count = index_glossary(GLOSSARY_FILE)
    
    # Final statistics
    total_docs = collection.count()
    
    print("\n" + "=" * 60)
    print(" INDEXING COMPLETE!")
    print("=" * 60)
    print(f" Statistics:")
    print(f"   • Documents processed: {doc_count}")
    print(f"   • Document chunks: {chunk_count}")
    print(f"   • Glossary terms: {glossary_count}")
    print(f"   • Total embeddings: {total_docs}")
    print(f"   • Embedding model: {EMBEDDING_MODEL}")
    print(f"   • Collection name: {COLLECTION_NAME}")
    print(f"   • Database path: {DB_PERSIST_DIR}")
    print("=" * 60)
    
    # Verify collection
    print("\n Verifying collection...")
    sample = collection.peek(limit=3)
    print(f"   Sample documents in collection: {len(sample['ids'])}")
    if sample['documents']:
        print(f"   First doc preview: {sample['documents'][0][:100]}...")
    
    print("\n Ready for querying!")