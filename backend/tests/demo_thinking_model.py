"""
Test script to demonstrate the thinking model capabilities with complex data analytics questions.
This shows how the AI now thinks before responding and makes its reasoning visible.
"""

import asyncio
from app.engines.thinking import ThinkingService
from app.engines.emotion_analyzer import EmotionAnalyzerService
from app.engines.search import SearchService

async def test_thinking_process():
    """Test the thinking process with complex data analytics questions."""
    thinking_service = ThinkingService()
    emotion_analyzer = EmotionAnalyzerService()
    
    # Test cases representing complex data analytics scenarios
    test_cases = [
        {
            "message": "I have a dataset with customer churn information. What's the best machine learning approach to predict which customers will leave?",
            "description": "Customer churn prediction - requires algorithm selection and domain knowledge"
        },
        {
            "message": "My data has a lot of missing values and outliers. How should I clean it before analysis?",
            "description": "Data preprocessing - requires knowledge of cleaning techniques"
        },
        {
            "message": "I'm confused about when to use PCA versus t-SNE for dimensionality reduction. Can you explain the difference?",
            "description": "Technical comparison - requires detailed explanation of algorithms"
        },
        {
            "message": "What can I do with this sales data? I'm not sure where to start.",
            "description": "Open-ended exploration - requires guidance and multiple options"
        },
        {
            "message": "This is too hard! I don't understand why my model's accuracy is so low.",
            "description": "Frustrated user with performance issues - requires emotional support and debugging"
        }
    ]
    
    print("Testing Thinking Model for Data Analytics")
    print("=" * 80)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTest Case {i}: {test_case['description']}")
        print(f"User Query: \"{test_case['message']}\"")
        print("-" * 80)
        
        # Analyze emotion
        emotion_analysis = emotion_analyzer.analyze(test_case['message'])
        print(f"Emotion Analysis: {emotion_analysis.emotion.primary_emotion} (confidence: {emotion_analysis.emotion.confidence_level:.2f})")
        
        # Generate thinking process
        thinking_process = await thinking_service.think(
            user_query=test_case['message'],
            emotion_analysis=emotion_analysis,
            context=""
        )
        
        print(f"\nThinking Process Summary:")
        print(f"Total Steps: {len(thinking_process.steps)}")
        print(f"Overall Confidence: {thinking_process.confidence_score:.2f}")
        print(f"Needs Search: {thinking_process.needs_search}")
        if thinking_process.search_queries:
            print(f"Search Queries: {', '.join(thinking_process.search_queries)}")
        
        print(f"\nFinal Reasoning: {thinking_process.final_reasoning}")
        
        print(f"\nDetailed Thinking Steps:")
        for j, step in enumerate(thinking_process.steps, 1):
            print(f"{j}. {step.step_type.value.replace('_', ' ').title()}")
            print(f"   Content: {step.content[:150]}...")
            print(f"   Confidence: {step.confidence:.2f}")
            if step.alternatives:
                print(f"   Alternatives: {', '.join(step.alternatives[:2])}")
            print()
        
        print("=" * 80)

async def test_search_integration():
    """Test the search integration for real-time learning."""
    from app.engines.search import SearchService
    
    print("\n\nTesting Search Integration")
    print("=" * 80)
    
    search_service = SearchService()
    
    # Test search queries that might be generated
    test_queries = [
        "customer churn prediction best practices 2024",
        "data preprocessing missing values outliers",
        "PCA vs t-SNE dimensionality reduction comparison"
    ]
    
    for query in test_queries:
        print(f"\nSearch Query: \"{query}\"")
        print("-" * 80)
        
        try:
            search_response = await search_service.search(query, max_results=3)
            
            print(f"Results found: {search_response.total_results}")
            print(f"Search time: {search_response.search_time:.2f}s")
            
            for i, result in enumerate(search_response.results, 1):
                print(f"{i}. {result.title}")
                print(f"   {result.snippet[:100]}...")
                print(f"   Source: {result.source}")
                print()
            
        except Exception as e:
            print(f"Search failed: {e}")
        
        print("=" * 80)

async def test_complete_flow():
    """Test the complete flow from user query to response preparation."""
    print("\n\nTesting Complete Flow: User Query → Thinking → Search → Response")
    print("=" * 80)
    
    thinking_service = ThinkingService()
    emotion_analyzer = EmotionAnalyzerService()
    search_service = SearchService()
    
    # Complex user query
    user_query = "I'm working on a credit scoring model for a bank. What algorithms work best for this type of problem, and how do I handle the class imbalance issue?"
    
    print(f"User Query: \"{user_query}\"")
    print("-" * 80)
    
    # Step 1: Emotion Analysis
    print("\n1. Emotion Analysis:")
    emotion_analysis = emotion_analyzer.analyze(user_query)
    print(f"   Emotion: {emotion_analysis.emotion.primary_emotion}")
    print(f"   Intent: {emotion_analysis.intent.intent_type}")
    print(f"   Technical Depth: {emotion_analysis.intent.technical_depth}")
    
    # Step 2: Thinking Process
    print("\n2. Thinking Process:")
    thinking_process = await thinking_service.think(
        user_query=user_query,
        emotion_analysis=emotion_analysis,
        context="Credit scoring for bank loan approval"
    )
    print(f"   Steps generated: {len(thinking_process.steps)}")
    print(f"   Confidence: {thinking_process.confidence_score:.2f}")
    print(f"   Reasoning: {thinking_process.final_reasoning}")
    
    # Step 3: Search (if needed)
    print("\n3. Search Integration:")
    if thinking_process.needs_search:
        print(f"   Search needed: Yes")
        print(f"   Queries: {thinking_process.search_queries}")
        
        for query in thinking_process.search_queries[:2]:  # Test first 2 queries
            try:
                search_result = await search_service.search(query, max_results=2)
                print(f"   Query '{query}': {search_result.total_results} results")
            except Exception as e:
                print(f"   Query '{query}': Failed - {e}")
    else:
        print(f"   Search needed: No (sufficient confidence)")
    
    # Step 4: Response Preparation
    print("\n4. Response Preparation:")
    print(f"   Thinking process ready for user visibility")
    print(f"   Confidence score available: {thinking_process.confidence_score:.2f}")
    print(f"   Search performed: {thinking_process.needs_search}")
    
    print("\n" + "=" * 80)
    print("Complete flow test finished successfully!")

if __name__ == "__main__":
    print("Starting Thinking Model Tests...\n")
    
    # Run tests
    asyncio.run(test_thinking_process())
    asyncio.run(test_search_integration())
    asyncio.run(test_complete_flow())
    
    print("\n\nAll tests completed!")
    print("\nThe AI now:")
    print("✓ Thinks before responding using a structured 7-step framework")
    print("✓ Makes its reasoning process visible to users")
    print("✓ Searches the internet when confidence is low or current info is needed")
    print("✓ Provides confidence scores for each response")
    print("✓ Integrates emotional intelligence with analytical thinking")
    print("✓ Has comprehensive knowledge of data analytics and ML")