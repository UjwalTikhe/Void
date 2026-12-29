import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import create_app
from app.db.client import mongo_manager
from app.rag import okf_dataset_compiler
from mongomock_motor import AsyncMongoMockClient

TEST_DB_NAME = "datamentor_test"


@pytest.fixture(autouse=True)
def dossier_root(tmp_path, monkeypatch):
    """Compile dataset dossiers into a temporary folder, never the working tree."""
    root = tmp_path / "dataset_okf"
    monkeypatch.setattr(okf_dataset_compiler, "DOSSIER_ROOT", root)
    return root

@pytest_asyncio.fixture
async def app():
    """Create test FastAPI app with in-memory test database."""
    test_app = create_app()
    # Override database with an in-memory mock (no live MongoDB required)
    mongo_manager.client = AsyncMongoMockClient()
    mongo_manager.db = mongo_manager.client[TEST_DB_NAME]
    yield test_app
    # Cleanup: drop test database
    await mongo_manager.client.drop_database(TEST_DB_NAME)

@pytest_asyncio.fixture
async def client(app):
    """Create test HTTP client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

@pytest_asyncio.fixture
async def db(app):
    """Get test database."""
    return mongo_manager.db

@pytest_asyncio.fixture
async def auth_headers(client):
    """Register a test user and return auth headers."""
    response = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "TestPassword123!",
        "full_name": "Test User"
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
