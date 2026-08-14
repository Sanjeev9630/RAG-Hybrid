from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.db.qdrant import init_qdrant


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[start] Starting application...")
    init_qdrant()
    yield
    print("[stop] Shutting down application...")


app = FastAPI(title="DocAI RAG Playground", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
