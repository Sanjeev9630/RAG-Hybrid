
📄 Enterprise Knowledge Assistant (RAG System)

A production-ready Retrieval-Augmented Generation (RAG) system that enables users to upload documents and query them using natural language. The system performs semantic search over documents and generates context-aware answers using LLMs.


🚀 Features
📂 Upload PDFs / documents
✂️ Intelligent text chunking
🔎 Semantic search using vector embeddings
🧠 Context-aware answer generation (RAG)
⚡ Streaming-ready architecture (LLM responses)
🧩 Multi-tenant support
🚀 Redis caching for performance
🐳 Fully containerized (Docker)


Client → FastAPI → RAG Pipeline
                     ↓
        ┌──────── Embeddings (OpenAI)
        │
        ├── Qdrant (Vector DB)
        │
        ├── Redis (Caching)
        │
        └── LLM (Answer Generation)


⚙️ Tech Stack
 - Backend: FastAPI
 - Vector DB: Qdrant
 - Cache: Redis
 - Database: PostgreSQL (metadata / extensibility)
 - Embeddings & LLM: OpenAI API
 - Containerization: Docker


🧠 How It Works
1️⃣ Ingestion Pipeline
1. Upload PDF/document via API
2. Extract text
3. Split into chunks
4. Generate embeddings using OpenAI
5. Store in Qdrant with metadata
    Document → Chunks → Embeddings → Qdrant

2️⃣ Query Pipeline
1. User sends query
2. Query is embedded
3. Vector search performed in Qdrant
4. Top-k relevant chunks retrieved
5. Context passed to LLM
6. Final answer generated
    Query → Embedding → Retrieval → Context → LLM → Answer    

3️⃣ Hybrid Search (Current Implementation)
- Semantic (vector) search using embeddings
- Lightweight keyword boosting for relevance    

4️⃣ Multi-Tenant Support
Each document is tagged with:   tenant_id
All queries are filtered by tenant, ensuring:
- Data isolation
- Scalability for multiple users/orgs

5️⃣ Caching (Redis)
Used for:
 - Query result caching
 - Reducing repeated LLM calls
 - Improving latency