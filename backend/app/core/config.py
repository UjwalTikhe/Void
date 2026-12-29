from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # App
    APP_NAME: str = "DataMentor AI"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # MongoDB
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "datamentor"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # JWT
    JWT_SECRET_KEY: str = "change-me-in-production-use-a-real-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False  # Set True in production (HTTPS only)
    
    # File Upload
    MAX_UPLOAD_SIZE_MB: int = 100
    UPLOAD_DIR: str = "uploads"
    
    # LLM
    LLM_PROVIDER: str = "ollama"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""

    # Ollama (local, free, no API key required)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "datamentor-ai"  # Custom model optimized for data analytics
    # Alternative models if custom model not available:
    # - "llama3.1:8b" (recommended balance of speed and quality)
    # - "mistral:7b" (good for conversations)
    # - "gemma2:9b" (Google's model, good for following instructions)
    # - "phi3:14b" (Microsoft's model, excellent for reasoning)
    # Seconds to wait for Ollama before falling back to a static reply.
    LLM_TIMEOUT_SECONDS: float = 120.0
    # Keep the local Ollama model warm in memory so back-to-back turns skip reloads.
    OLLAMA_KEEP_ALIVE: str = "30m"
    # Explicit context window & generation cap tuned for responsive CPU inference.
    OLLAMA_NUM_CTX: int = 4096
    OLLAMA_MAX_TOKENS: int = 768
    # How many prior turns of conversation to send as context.
    LLM_HISTORY_TURNS: int = 6
    
    # Embedding (Phase 3)
    EMBEDDING_PROVIDER: str = "local"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    # Vector DB (Phase 3). "qdrant" persists the index across restarts and falls
    # back to an in-process index when the server is not reachable.
    VECTOR_STORE_PROVIDER: str = "qdrant"
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""

    # Retrieval: how many knowledge chunks reach the prompt, and how much room
    # they get. The budget keeps the prompt small enough for CPU inference.
    RAG_TOP_K: int = 6
    RAG_CONTEXT_CHAR_BUDGET: int = 6000
    RAG_MAX_DOSSIER_CACHE: int = 32
    
    # Groundedness (Phase 3)
    GROUNDEDNESS_STRICTNESS_MODE: str = "review"
    
    # Internationalization
    DEFAULT_LANGUAGE: str = "en"

    # Power BI (Azure Entra app registration). Left empty, the connector reports
    # itself as not configured instead of pretending to work.
    POWERBI_TENANT_ID: str = ""
    POWERBI_CLIENT_ID: str = ""
    POWERBI_CLIENT_SECRET: str = ""
    POWERBI_REDIRECT_URI: str = "http://localhost:8000/api/v1/powerbi/callback"
    POWERBI_SCOPE: str = "https://analysis.windows.net/powerbi/api/.default offline_access"
    POWERBI_FRONTEND_URL: str = "http://localhost:3000"

    @property
    def powerbi_is_configured(self) -> bool:
        return bool(self.POWERBI_TENANT_ID and self.POWERBI_CLIENT_ID and self.POWERBI_CLIENT_SECRET)

    @property
    def powerbi_missing_env_vars(self) -> list[str]:
        candidates = {
            "POWERBI_TENANT_ID": self.POWERBI_TENANT_ID,
            "POWERBI_CLIENT_ID": self.POWERBI_CLIENT_ID,
            "POWERBI_CLIENT_SECRET": self.POWERBI_CLIENT_SECRET,
        }
        return [name for name, value in candidates.items() if not value]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
