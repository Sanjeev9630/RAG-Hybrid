from fastapi import FastAPI
from app.api.routes import router
from app.db.qdrant import init_qdrant
from contextlib import asynccontextmanager

app = FastAPI(title="Enterprise RAG with Qdrant")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 🔥 Startup logic
    print("🚀 Starting application...")
    init_qdrant()

    yield

    # 🧹 Shutdown logic (optional)
    print("🛑 Shutting down application...")

app.include_router(router)

