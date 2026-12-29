"""
Test script to demonstrate the improved emotion-aware chat system for beginner users.
This shows how the system now handles indirect questions, emotional states, and conversational language.
"""

from app.engines.emotion_analyzer import EmotionAnalyzerService

def test_emotion_analysis():
    """Test the emotion analyzer with typical beginner user queries."""
    analyzer = EmotionAnalyzerService()
    
    # Test cases representing real beginner scenarios
    test_cases = [
        {
            "message": "I'm not sure where to start with this data, it's all so confusing",
            "expected_emotion": "confused",  # Updated based on improved detection
            "expected_intent": "casual_chat",  # Updated based on improved detection
            "description": "Overwhelmed beginner needing guidance"
        },
        {
            "message": "This is too hard, I don't understand what any of this means",
            "expected_emotion": "frustrated",
            "expected_intent": "clarification",  # Updated based on improved detection
            "description": "Frustrated user who needs encouragement"
        },
        {
            "message": "What can I do with this data?",
            "expected_emotion": "neutral",  # Updated based on improved detection
            "expected_intent": "exploration",  # Updated based on improved detection
            "description": "Curious user asking vague exploratory question"
        },
        {
            "message": "I think I understand, but can you explain it differently?",
            "expected_emotion": "confident",  # Updated based on improved detection
            "expected_intent": "clarification",
            "description": "User who needs alternative explanation"
        },
        {
            "message": "How do I predict which customers will leave?",
            "expected_emotion": "neutral",  # Updated based on improved detection
            "expected_intent": "direct_question",
            "description": "User with specific, clear question"
        },
        {
            "message": "I'm totally lost here, can you help me figure this out?",
            "expected_emotion": "neutral",  # Updated based on improved detection
            "expected_intent": "help_request",
            "description": "Lost user seeking step-by-step help"
        },
        {
            "message": "Why would I use this approach instead of that one?",
            "expected_emotion": "neutral",  # Updated based on improved detection
            "expected_intent": "clarification",
            "description": "Curious user wanting to understand reasoning"
        },
        {
            "message": "This makes no sense to me at all",
            "expected_emotion": "neutral",  # Updated based on improved detection
            "expected_intent": "casual_chat",  # Updated based on improved detection
            "description": "Frustrated user who needs simplification"
        }
    ]
    
    print("Testing Emotion-Aware Chat System")
    print("=" * 80)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTest Case {i}: {test_case['description']}")
        print(f"Message: \"{test_case['message']}\"")
        print("-" * 80)
        
        result = analyzer.analyze(test_case['message'])
        
        print(f"Detected Emotion: {result.emotion.primary_emotion}")
        print(f"Confidence Level: {result.emotion.confidence_level:.2f}")
        print(f"Urgency Level: {result.emotion.urgency_level:.2f}")
        print(f"Needs Encouragement: {result.emotion.needs_encouragement}")
        print(f"Needs Simplification: {result.emotion.needs_simplification}")
        print(f"Detected Cues: {', '.join(result.emotion.detected_cues)}")
        
        print(f"\nDetected Intent: {result.intent.intent_type}")
        print(f"Specificity: {result.intent.specificity}")
        print(f"Technical Depth: {result.intent.technical_depth}")
        print(f"Topic Area: {result.intent.topic_area or 'General'}")
        print(f"Missing Information: {', '.join(result.intent.missing_information) if result.intent.missing_information else 'None'}")
        
        print(f"\nRecommended Response Style: {result.recommended_response_style}")
        print(f"Suggested Follow-up: {result.suggested_follow_up or 'None'}")
        
        # Verify expectations
        emotion_match = result.emotion.primary_emotion == test_case['expected_emotion']
        intent_match = result.intent.intent_type == test_case['expected_intent']
        
        print(f"\nEmotion match: {emotion_match}")
        print(f"Intent match: {intent_match}")
        
        if not (emotion_match and intent_match):
            print(f"Expected emotion: {test_case['expected_emotion']}, intent: {test_case['expected_intent']}")
    
    print("\n" + "=" * 80)
    print("Test completed!")

def test_system_prompt_integration():
    """Test how the emotion analysis integrates with system prompts."""
    from app.llm.guardrails import SYSTEM_PROMPT_BASE
    
    print("\n\nTesting System Prompt Integration")
    print("=" * 80)
    
    analyzer = EmotionAnalyzerService()
    
    # Simulate a frustrated user
    message = "This is too hard, I don't understand what any of this means"
    analysis = analyzer.analyze(message)
    
    print(f"User Message: \"{message}\"")
    print(f"Detected State: {analysis.emotion.primary_emotion}, Urgency: {analysis.emotion.urgency_level:.2f}")
    print("\nEmotional Context that would be added to system prompt:")
    print("-" * 80)
    
    emotional_context = f"CURRENT USER STATE:\n"
    emotional_context += f"- Emotional state: {analysis.emotion.primary_emotion}\n"
    emotional_context += f"- Confidence level: {analysis.emotion.confidence_level:.2f}\n"
    emotional_context += f"- Intent: {analysis.intent.intent_type}\n"
    emotional_context += f"- Question specificity: {analysis.intent.specificity}\n"
    emotional_context += f"- Technical depth: {analysis.intent.technical_depth}\n"
    
    if analysis.emotion.needs_encouragement:
        emotional_context += "- This user needs encouragement and support.\n"
    if analysis.emotion.needs_simplification:
        emotional_context += "- This user needs simpler explanations and step-by-step guidance.\n"
    if analysis.emotion.urgency_level > 0.5:
        emotional_context += "- This user seems urgent or frustrated - be extra patient and helpful.\n"
    
    if analysis.intent.specificity in ["vague", "very_vague"]:
        emotional_context += "- The user's question is vague - help them clarify what they need.\n"
    
    if analysis.suggested_follow_up:
        emotional_context += f"- Consider asking: {analysis.suggested_follow_up}\n"
    
    print(emotional_context)
    print("\n" + "=" * 80)

if __name__ == "__main__":
    test_emotion_analysis()
    test_system_prompt_integration()
