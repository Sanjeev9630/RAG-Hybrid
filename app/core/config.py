import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    QDRANT_HOST = "localhost"
    QDRANT_PORT = 6333
    REDIS_HOST = "localhost"
    REDIS_PORT = 6379

settings = Settings()    