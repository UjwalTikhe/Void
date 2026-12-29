"""Verification for the Ollama-backed chat assistant.

Runs without MongoDB or Ollama installed: a stub HTTP server stands in for the
Ollama daemon and the repositories are replaced with in-memory fakes.
"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from app.engines.chat.service import ChatService
from app.llm.providers.ollama_provider import OllamaProvider

CAPTURED: dict[str, Any] = {}


class FakeOllama(BaseHTTPRequestHandler):
    """Minimal stand-in for the Ollama /api/chat and /api/tags endpoints."""

    reply = "Random Forest suits this because the target is categorical."

    def log_message(self, *args):  # silence request logging
        pass

    def _send(self, payload: dict, status: int = 200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send({"models": [{"name": "llama3.2:3b"}]})
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        CAPTURED["payload"] = json.loads(self.rfile.read(length) or b"{}")
        if "/api/chat" not in self.path:
            self._send({"error": "not found"}, 404)
            return
        self._send({
            "model": CAPTURED["payload"].get("model"),
            "message": {"role": "assistant", "content": self.reply},
            "prompt_eval_count": 120,
            "eval_count": 30,
            "done_reason": "stop",
        })


def start_server() -> tuple[HTTPServer, str]:
    server = HTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


class FakeConvRepo:
    """Mimics ConversationRepository, including write-through to the doc."""

    def __init__(self):
        self.messages = []
        self._conv = None

    async def find_by_project(self, project_id, user_id):
        return self._conv

    async def create(self, model):
        self._conv = model
        return model

    async def append_message(self, conversation_id, message):
        self.messages.append(message)
        # The real repository pushes into the stored document too.
        if self._conv is not None:
            self._conv.messages.append(message)


class FakeAnalysisRepo:
    def __init__(self, analyses):
        self._analyses = analyses

    async def find_by_project(self, project_id):
        return self._analyses


def make_service(conversations, analyses):
    svc = ChatService.__new__(ChatService)
    svc.db = None
    svc.conversations = conversations
    svc.analyses = FakeAnalysisRepo(analyses)
    svc.profiles = None
    return svc


def analysis_fixture():
    from app.db.repositories.analysis_repository import AnalysisResultModel
    from app.engines.problem_detection.schemas import ProblemStatement
    from app.engines.recommendation.schemas import Recommendation

    return AnalysisResultModel(
        dataset_id="ds1",
        project_id="p1",
        user_id="u1",
        status="completed",
        target_column="churn",
        problem_type="classification",
        problems=[ProblemStatement(
            problem_type="missing_values",
            title="High missingness in tenure",
            description="many nulls",
            severity="critical",
            evidence_columns=["tenure"],
            affects="preprocessing",
        )],
        recommendations=[Recommendation(
            algorithm_id="rf",
            name="Random Forest",
            category="ensemble",
            match_score=0.91,
            reasons=["Handles mixed types well"],
            caveats=["Slower to train"],
            required_preprocessing=["impute_tenure"],
        )],
    )



async def main() -> int:
    server, base_url = start_server()
    failures = []

    def check(name, cond, detail=""):
        status = "PASS" if cond else "FAIL"
        extra = f" -> {detail}" if detail and not cond else ""
        print(f"  {status}  {name}{extra}")
        if not cond:
            failures.append(name)

    # Point the chat service at the stub server instead of the real daemon.
    import app.engines.chat.service as svc_mod
    from app.llm import factory
    orig_get = factory.get_llm_provider
    svc_mod.get_llm_provider = lambda *a, **k: OllamaProvider(
        base_url=base_url, model="llama3.2:3b"
    )

    print("\n1. Real LLM reply, grounded in analysis")
    convs = FakeConvRepo()
    svc = make_service(convs, [analysis_fixture()])
    reply = await svc.chat("p1", "u1", "Which algorithm should I use?", dataset_id="ds1")
    payload = CAPTURED["payload"]
    check("assistant returns model text", reply.content == FakeOllama.reply, reply.content)
    check("grounded flag true", reply.grounded is True)
    check("citations include target column", "churn" in reply.citations, str(reply.citations))
    check("citations include algorithm", "Random Forest" in reply.citations)
    check("system prompt sent first", payload["messages"][0]["role"] == "system")
    sysmsg = payload["messages"][0]["content"]
    check("guardrails injected", "You are DataMentor AI" in sysmsg)
    check("analysis grounded in prompt", "churn" in sysmsg and "Random Forest" in sysmsg)
    check("expertise level passed", "beginner" in sysmsg)
    check("user question forwarded", payload["messages"][-1]["content"] == "Which algorithm should I use?")
    check("model name used", payload["model"] == "llama3.2:3b")
    check("user msg persisted", any(m.role == "user" for m in convs.messages))

    print("\n2. Follow-up keeps conversation history")
    CAPTURED.clear()
    await svc.chat("p1", "u1", "Why that one?")
    roles = [m["role"] for m in CAPTURED["payload"]["messages"]]
    check("history replayed", roles.count("user") >= 2, str(roles))

    print("\n3. No analysis -> honest fallback, not invented detail")
    r3 = await make_service(FakeConvRepo(), []).chat("p2", "u1", "What is my target column?")
    check("still answers via LLM", r3.content == FakeOllama.reply)
    check("marked ungrounded", r3.grounded is False)
    check("no fabricated citations", r3.citations == [], str(r3.citations))
    check("prompt admits no analysis", "No completed analysis" in CAPTURED["payload"]["messages"][0]["content"])

    print("\n4. Ollama offline -> graceful, actionable message")
    svc_mod.get_llm_provider = lambda *a, **k: OllamaProvider(
        base_url="http://127.0.0.1:1", timeout=2.0
    )
    r4 = await make_service(FakeConvRepo(), [analysis_fixture()]).chat("p3", "u1", "hello")
    check("no exception raised", isinstance(r4.content, str))
    # Windows may refuse (ConnectError) or drop (timeout); both must degrade.
    check("explains the cause",
          "Could not reach Ollama" in r4.content or "timed out" in r4.content,
          r4.content[:80])
    check("tells user the fix", "ollama serve" in r4.content)
    check("still shows analysis", "Random Forest" in r4.content)
    check("marked ungrounded", r4.grounded is False)

    print("\n5. Missing model -> install hint")
    class NotFound(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    nf = HTTPServer(("127.0.0.1", 0), NotFound)
    threading.Thread(target=nf.serve_forever, daemon=True).start()
    nf_url = f"http://127.0.0.1:{nf.server_address[1]}"
    svc_mod.get_llm_provider = lambda *a, **k: OllamaProvider(
        base_url=nf_url, model="nope:1b", timeout=3.0
    )
    r5 = await make_service(FakeConvRepo(), []).chat("p4", "u1", "hi")
    check("suggests ollama pull", "ollama pull nope:1b" in r5.content, r5.content[:120])
    nf.shutdown()

    print("\n6. Provider construction + availability probe")
    p = OllamaProvider(base_url=base_url)
    check("is_available True when up", await p.is_available() is True)
    check("is_available False when down",
          await OllamaProvider(base_url="http://127.0.0.1:1").is_available() is False)
    check("trailing slash normalised",
          OllamaProvider(base_url="http://x/").api_url == "http://x/api/chat")
    check("list_models works", await p.list_models() == ["llama3.2:3b"])

    svc_mod.get_llm_provider = orig_get
    server.shutdown()

    print("\n" + ("ALL CHECKS PASSED" if not failures else f"FAILURES: {failures}"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
