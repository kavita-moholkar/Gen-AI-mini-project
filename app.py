import streamlit as st
import chromadb
from sentence_transformers import SentenceTransformer
from ollama import Client
from typing import List, Dict, Tuple
import time

# ==================== PAGE CONFIG ====================
st.set_page_config(
    page_title="Finance Assistant",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== CONFIGURATION ====================
DB_PERSIST_DIR = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\embeddings"
COLLECTION_NAME = "financial_knowledge"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
LLM_MODEL = "mistral"

# ==================== STYLING ====================
st.markdown("""
    <style>
    /* Main headers - highly visible */
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        color: #60a5fa !important;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        text-align: center;
        color: #9ca3af !important;
        margin-bottom: 2rem;
        font-size: 1.1rem;
    }
    
    /* Input box - visible in dark theme */
    .stTextInput input {
        font-size: 1.1rem !important;
        border: 2px solid #4b5563 !important;
        border-radius: 10px !important;
        padding: 12px !important;
        background-color: #1f2937 !important;
        color: #f3f4f6 !important;
        transition: all 0.3s ease !important;
    }
    
    .stTextInput input:focus {
        border-color: #60a5fa !important;
        background-color: #111827 !important;
        box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.3) !important;
    }
    
    .stTextInput input:not(:placeholder-shown) {
        background-color: #064e3b !important;
        border-color: #10b981 !important;
    }
    
    .stTextInput input::placeholder {
        color: #6b7280 !important;
    }
    
    /* Chat messages - clearly visible */
    .chat-message {
        padding: 1.2rem;
        border-radius: 12px;
        margin-bottom: 1rem;
        border: 1px solid #374151;
    }
    .user-message {
        background-color: #1e3a8a !important;
        color: #e0e7ff !important;
        border-left: 4px solid #3b82f6;
    }
    .assistant-message {
        background-color: #1f2937 !important;
        color: #f3f4f6 !important;
        border-left: 4px solid #10b981;
    }
    
    /* Source boxes - better contrast */
    .source-box {
        background-color: #374151 !important;
        color: #d1d5db !important;
        padding: 12px;
        border-radius: 8px;
        margin: 8px 0;
        border-left: 3px solid #60a5fa;
    }
    
    /* Buttons - more visible */
    .stButton button {
        background-color: #2563eb !important;
        color: white !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.5rem 1rem !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
    }
    
    .stButton button:hover {
        background-color: #1d4ed8 !important;
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4) !important;
    }
    
    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: #111827 !important;
    }
    
    section[data-testid="stSidebar"] .stMarkdown {
        color: #e5e7eb !important;
    }
    
    /* Make all text visible */
    .stMarkdown, p, span, div {
        color: #e5e7eb !important;
    }
    
    /* Expander styling */
    .streamlit-expanderHeader {
        background-color: #1f2937 !important;
        color: #f3f4f6 !important;
        border: 1px solid #374151 !important;
        border-radius: 8px !important;
    }
    
    /* Example buttons */
    div[data-testid="column"] button {
        background-color: #374151 !important;
        color: #e5e7eb !important;
        border: 1px solid #4b5563 !important;
    }
    
    div[data-testid="column"] button:hover {
        background-color: #4b5563 !important;
        border-color: #60a5fa !important;
    }
    </style>
""", unsafe_allow_html=True)

# ==================== INITIALIZATION ====================
@st.cache_resource
def load_models():
    """Load embedding model and initialize connections (cached)"""
    with st.spinner("🔧 Loading models..."):
        embed_model = SentenceTransformer(EMBEDDING_MODEL)
        client = chromadb.PersistentClient(path=DB_PERSIST_DIR)
        
        try:
            collection = client.get_collection(COLLECTION_NAME)
        except:
            st.error(f" Collection '{COLLECTION_NAME}' not found! Please run the indexing script first.")
            st.stop()
        
        ollama_client = Client()
        
    return embed_model, collection, ollama_client

embed_model, collection, ollama_client = load_models()

# ==================== SESSION STATE ====================
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

if 'show_sources' not in st.session_state:
    st.session_state.show_sources = True

if 'top_k' not in st.session_state:
    st.session_state.top_k = 5

if 'min_similarity' not in st.session_state:
    st.session_state.min_similarity = 0.3

# ==================== HELPER FUNCTIONS ====================
def retrieve_context(query: str, top_k: int) -> Dict:
    """Retrieve relevant chunks from ChromaDB"""
    query_embedding = embed_model.encode(query).tolist()
    
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    
    return results

def format_context(results: Dict, min_similarity: float) -> Tuple[str, List[str]]:
    """Format retrieved chunks and extract sources"""
    if not results['documents'][0]:
        return "", []
    
    context_parts = []
    sources = []
    
    for doc, metadata, distance in zip(
        results['documents'][0],
        results['metadatas'][0],
        results['distances'][0]
    ):
        similarity = 1 - distance
        
        if similarity < min_similarity:
            continue
        
        source_type = metadata.get('source_type', 'unknown')
        source = metadata.get('source', 'unknown')
        
        if source_type == 'glossary':
            term = metadata.get('term', '')
            context_parts.append(f"[Glossary - {term}]: {doc}")
            sources.append(f" Glossary: {term} (similarity: {similarity:.2%})")
        else:
            chunk_idx = metadata.get('chunk_index', 0)
            context_parts.append(f"[Document: {source}, Chunk {chunk_idx}]: {doc}")
            sources.append(f"📄 {source} - Chunk {chunk_idx} (similarity: {similarity:.2%})")
    
    context = "\n\n".join(context_parts)
    return context, sources

def generate_answer(query: str, context: str) -> str:
    """Generate answer using Ollama LLM"""
    
    if context.strip():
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
        
        if hasattr(response, 'message'):
            return response.message.content
        elif hasattr(response, 'content'):
            return response.content
        else:
            return str(response)
            
    except Exception as e:
        return f" Error generating answer: {e}"

# ==================== SIDEBAR ====================
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    
    # # Retrieval settings
    # st.session_state.top_k = st.slider(
    #     "Number of chunks to retrieve",
    #     min_value=1,
    #     max_value=10,
    #     value=st.session_state.top_k,
    #     help="How many relevant chunks to retrieve from the database"
    # )
    
    # st.session_state.min_similarity = st.slider(
    #     "Minimum similarity threshold",
    #     min_value=0.0,
    #     max_value=1.0,
    #     value=st.session_state.min_similarity,
    #     step=0.05,
    #     help="Filter out chunks below this similarity score"
    # )
    
    # st.session_state.show_sources = st.checkbox(
    #     "Show sources",
    #     value=st.session_state.show_sources,
    #     help="Display which documents were used to generate the answer"
    # )
    
    # st.markdown("---")
    
    # # System info
    # st.markdown("### System Info")
    # st.info(f"""
    # **Documents:** {collection.count():,}  
    # **Embedding Model:** {EMBEDDING_MODEL}  
    # **LLM:** {LLM_MODEL}
    # """)
    
    # st.markdown("---")
    
    # Actions
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()
    
    if st.button("Export Chat", use_container_width=True):
        if st.session_state.chat_history:
            chat_text = "\n\n".join([
                f"{'USER' if msg['role'] == 'user' else 'ASSISTANT'}: {msg['content']}"
                for msg in st.session_state.chat_history
            ])
            st.download_button(
                label="Download Chat",
                data=chat_text,
                file_name="finance_chat.txt",
                mime="text/plain",
                use_container_width=True
            )
        else:
            st.warning("No chat history to export")
    
    st.markdown("---")
    st.markdown("### 💡 Tips")
    st.markdown("""
    - Ask specific questions
    - Try terms from your documents
    - Adjust settings for better results
    """)

# ==================== MAIN CONTENT ====================
# Header
st.markdown('<p class="main-header"> Finance Assistant</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Ask questions about financial documents and glossary terms</p>', unsafe_allow_html=True)

# Display chat history
for message in st.session_state.chat_history:
    role = message['role']
    content = message['content']
    
    if role == 'user':
        st.markdown(f'<div class="chat-message user-message">👤 <b>You:</b><br>{content}</div>', 
                   unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="chat-message assistant-message">🤖 <b>Assistant:</b><br>{content}</div>', 
                   unsafe_allow_html=True)
        
        # Show sources if available
        if 'sources' in message and message['sources'] and st.session_state.show_sources:
            with st.expander("View Sources", expanded=False):
                for source in message['sources']:
                    st.markdown(f'<div class="source-box">{source}</div>', unsafe_allow_html=True)

# Input area
st.markdown("---")
col1, col2 = st.columns([6, 1])

with col1:
    user_query = st.text_input(
        "Ask your question:",
        placeholder="e.g., What is a mutual fund?",
        label_visibility="collapsed",
        key="user_input"
    )

with col2:
    submit_button = st.button("Send", use_container_width=True, type="primary")

# Process query
if submit_button and user_query:
    # Add user message to chat
    st.session_state.chat_history.append({
        'role': 'user',
        'content': user_query
    })
    
    # Show processing status
    with st.spinner("Searching knowledge base..."):
        # Retrieve context
        results = retrieve_context(user_query, st.session_state.top_k)
        context, sources = format_context(results, st.session_state.min_similarity)
    
    with st.spinner("Generating answer..."):
        # Generate answer
        answer = generate_answer(user_query, context)
        time.sleep(0.5)  # Brief pause for better UX
    
    # Add assistant message to chat
    st.session_state.chat_history.append({
        'role': 'assistant',
        'content': answer,
        'sources': sources
    })
    
    # Rerun to display new messages
    st.rerun()

# Example questions
# if not st.session_state.chat_history:
#     st.markdown("###Example Questions")
    
#     example_cols = st.columns(3)
    
#     examples = [
#         "What is diversification?",
#         "Explain mutual funds",
#         "What are the risks of bonds?",
#         "Define asset allocation",
#         "How does compound interest work?",
#         "What is a stock market index?"
#     ]
    
#     for idx, example in enumerate(examples):
#         col = example_cols[idx % 3]
#         with col:
#             if st.button(example, key=f"example_{idx}", use_container_width=True):
#                 st.session_state.chat_history.append({
#                     'role': 'user',
#                     'content': example
#                 })
#                 st.rerun()

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #9ca3af; font-size: 0.9rem;'>
    Powered by Mistral (Ollama) • ChromaDB • Sentence Transformers<br>
    Built with Streamlit ❤️
</div>
""", unsafe_allow_html=True)