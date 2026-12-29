"""Quick smoke test for the assistant upgrade changes."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

print("=" * 60)
print("ASSISTANT UPGRADE SMOKE TESTS")
print("=" * 60)

# Test 1: Backend imports
print("\n[1] Backend imports...")
from app.engines.chat.service import ChatService
from app.engines.chat.schemas import ChatRequest, ChatResponse
from app.db.repositories.conversation_repository import ConversationRepository, ChatMessage
from app.db.repositories.dataset_repository import DatasetRepository
from app.agents.tools import _dataset
from app.llm.guardrails import SYSTEM_PROMPT_BASE
print("    ✅ All imports OK")

# Test 2: ChatMessage has suggestions field
print("\n[2] ChatMessage.suggestions field...")
msg = ChatMessage(role="assistant", content="test", timestamp="2024-01-01T00:00:00Z", suggestions=["a", "b"])
assert msg.suggestions == ["a", "b"], "suggestions field missing"
msg2 = ChatMessage(role="assistant", content="test", timestamp="2024-01-01T00:00:00Z")
assert msg2.suggestions == [], "default suggestions should be []"
print("    ✅ ChatMessage.suggestions works")

# Test 3: ChatResponse has suggestions field
print("\n[3] ChatResponse.suggestions field...")
resp = ChatResponse(message="hi", suggestions=["x", "y"])
assert resp.suggestions == ["x", "y"]
resp2 = ChatResponse(message="hi")
assert resp2.suggestions == []
print("    ✅ ChatResponse.suggestions works")

# Test 4: ConversationRepository.update_dataset exists
print("\n[4] ConversationRepository.update_dataset method...")
assert hasattr(ConversationRepository, "update_dataset"), "update_dataset missing"
print("    ✅ update_dataset method exists")

# Test 5: Suggestion generator
print("\n[5] _suggest_follow_ups logic...")
tips = ChatService._suggest_follow_ups("preview first 5 rows", "Here are the rows", "", None)
assert len(tips) > 0 and len(tips) <= 4, f"Expected 1-4 suggestions, got {len(tips)}"
assert any("quality" in t.lower() or "profile" in t.lower() for t in tips)
print(f"    ✅ Suggestions for 'preview': {tips}")

tips2 = ChatService._suggest_follow_ups("check data quality", "Quality score is 85", "", None)
assert len(tips2) > 0 and len(tips2) <= 4
print(f"    ✅ Suggestions for 'quality': {tips2}")

tips3 = ChatService._suggest_follow_ups("what is the max value", "The max is 208", "", None)
assert len(tips3) > 0 and len(tips3) <= 4
print(f"    ✅ Suggestions for 'max value': {tips3}")

# Test 6: System prompt has response format section
print("\n[6] System prompt response format...")
assert "RESPONSE FORMAT" in SYSTEM_PROMPT_BASE, "RESPONSE FORMAT section missing"
assert "**bold**" in SYSTEM_PROMPT_BASE, "Bold stat instruction missing"
assert "150 words" in SYSTEM_PROMPT_BASE, "Word limit instruction missing"
print("    ✅ System prompt includes Quadratic-style formatting rules")

# Test 7: Friendly error message
print("\n[7] Friendly error message in _dataset...")
import inspect
source = inspect.getsource(_dataset)
assert "No dataset has been uploaded" in source, "Friendly error message not found"
assert "Upload tab" in source or "Go to the Upload" in source, "Upload guidance not found"
print("    ✅ Error message is user-friendly")

print("\n" + "=" * 60)
print("ALL 7 TESTS PASSED ✅")
print("=" * 60)
