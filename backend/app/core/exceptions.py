from __future__ import annotations
from fastapi import Request, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

class DataMentorException(Exception):
    def __init__(self, status_code: int, detail: str, headers: dict | None = None):
        self.status_code = status_code
        self.detail = detail
        self.headers = headers

class AuthenticationError(DataMentorException):
    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})

class AuthorizationError(DataMentorException):
    def __init__(self, detail: str = "Not authorized"):
        super().__init__(status_code=403, detail=detail)

class NotFoundError(DataMentorException):
    def __init__(self, detail: str = "Resource not found"):
        super().__init__(status_code=404, detail=detail)

class ConflictError(DataMentorException):
    def __init__(self, detail: str = "Resource conflict"):
        super().__init__(status_code=409, detail=detail)

class ValidationError(DataMentorException):
    def __init__(self, detail: str = "Validation error"):
        super().__init__(status_code=422, detail=detail)

class DatasetValidationError(DataMentorException):
    def __init__(self, detail: str = "Dataset validation error"):
        super().__init__(status_code=422, detail=detail)

class ProfilingError(DataMentorException):
    def __init__(self, detail: str = "Profiling error"):
        super().__init__(status_code=500, detail=detail)

class DatabaseUnavailableError(DataMentorException):
    def __init__(self, detail: str = (
        "The database is not connected, so this feature cannot run. Start MongoDB "
        "(docker-compose up -d mongodb) and restart the backend."
    )):
        super().__init__(status_code=503, detail=detail)

class WorkerUnavailableError(DataMentorException):
    def __init__(self, detail: str = (
        "The background worker is not reachable. Start Redis and the Celery worker "
        "(celery -A app.worker.celery_app worker --loglevel=info) and try again."
    )):
        super().__init__(status_code=503, detail=detail)

class LLMProviderError(DataMentorException):
    def __init__(self, detail: str = "LLM provider error"):
        super().__init__(status_code=503, detail=detail)

class PowerBINotConfiguredError(DataMentorException):
    def __init__(self, missing: list[str] | None = None):
        names = ", ".join(missing) if missing else "POWERBI_TENANT_ID, POWERBI_CLIENT_ID, POWERBI_CLIENT_SECRET"
        super().__init__(status_code=503, detail=(
            "Power BI is not configured on this server, so nothing can be connected yet. "
            f"Register an app in Azure Entra ID and add {names} to backend/.env, then restart the backend."
        ))

class PowerBINotConnectedError(DataMentorException):
    def __init__(self, detail: str = (
        "Your Power BI account is not connected yet. Connect it from the Power BI page first, "
        "then ask for a chart."
    )):
        super().__init__(status_code=409, detail=detail)

class PowerBIError(DataMentorException):
    def __init__(self, detail: str = "Power BI could not complete that request."):
        super().__init__(status_code=502, detail=detail)

class ChartBuildError(DataMentorException):
    """The request could not be turned into a chart.

    The detail is always written for the person who asked, because the chat
    shows it verbatim instead of failing silently.
    """
    def __init__(self, detail: str):
        super().__init__(status_code=422, detail=detail)

class ChartSourceError(DataMentorException):
    def __init__(self, detail: str = "The data behind this chart could not be read."):
        super().__init__(status_code=409, detail=detail)

class RateLimitError(DataMentorException):
    def __init__(self, detail: str = "Rate limit exceeded"):
        super().__init__(status_code=429, detail=detail)

class AgentDecisionError(DataMentorException):
    def __init__(self, detail: str = "The assistant could not work out a valid plan for that message."):
        super().__init__(status_code=500, detail=detail)

def _humanise(error: dict) -> tuple[str, str]:
    """Turn one FastAPI validation error into (field, readable message)."""
    loc = error.get("loc") or ()
    field = str(loc[-1]) if loc else "request"
    label = field.replace("_", " ").capitalize()
    if field == "email":
        return field, "Please enter a valid email address, like you@example.com."
    if error.get("type") == "missing":
        return field, f"{label} is required."
    if error.get("type") in ("string_too_short", "too_short"):
        return field, f"{label} is too short."
    return field, f"{label} is not valid."


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(DataMentorException)
    async def datamentor_exception_handler(request: Request, exc: DataMentorException):
        content = {"error": {"code": exc.__class__.__name__, "message": exc.detail, "details": None}}
        if exc.headers:
            return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Keep the envelope shape the clients already parse.

        The default body is a list of Pydantic internals (type, loc, ctx), which
        surfaces as unreadable text in the UI and leaks validator details.
        """
        issues = [_humanise(error) for error in exc.errors()]
        content = {
            "error": {
                "code": "ValidationError",
                "message": issues[0][1] if issues else "The request is not valid.",
                "details": [{"field": name, "message": message} for name, message in issues],
            }
        }
        return JSONResponse(status_code=422, content=content)

