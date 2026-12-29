from __future__ import annotations
import logging
from datetime import datetime
from typing import Optional, List
from .schemas import ThinkingProcess, ThinkingStep, ThinkingStepType
from app.llm.factory import get_llm_provider
from app.llm.schemas import LLMRequest, LLMMessage
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)

class ThinkingService:
    """Service for implementing structured thinking before AI responses."""
    
    def __init__(self):
        self.thinking_prompt_template = """
You are an AI assistant that thinks before answering. Follow this structured thinking process for the user's query:

USER QUERY: {user_query}

THINKING FRAMEWORK:
1. PROBLEM DECOMPOSITION: What is the core question? What type of problem is this?
2. CONTEXTUAL ANALYSIS: What is the user's expertise level? What is their emotional state?
3. KNOWLEDGE RETRIEVAL: What relevant concepts apply? What algorithms/methods are appropriate?
4. SOLUTION FORMULATION: What is the recommended approach? What are the step-by-step actions?
5. EXPLANATION PLANNING: How can I explain this clearly? What analogies would help?
6. RESPONSE STRUCTURING: How should I organize the final answer?
7. QUALITY CHECK: Is the answer accurate, complete, and actionable?

Please provide your thinking process in this structured format. For each step, provide:
- Your analysis
- Your confidence level (0.0 to 1.0)
- Any alternative approaches you considered

Format your response as:
THINKING_PROCESS_START
[Step 1]: Problem Decomposition
Analysis: [your analysis]
Confidence: [0.0-1.0]
Alternatives: [alternative 1, alternative 2, ...]

[Step 2]: Contextual Analysis
Analysis: [your analysis]
Confidence: [0.0-1.0]
Alternatives: [alternative 1, alternative 2, ...]

... continue for all 7 steps ...

THINKING_PROCESS_END
"""
    
    async def think(self, user_query: str, emotion_analysis=None, context: str = "") -> ThinkingProcess:
        """Generate a structured thinking process for the user's query."""
        thinking_process = ThinkingProcess(
            user_query=user_query,
            steps=[],
            final_reasoning="",
            confidence_score=0.0,
            created_at=datetime.now()
        )
        
        try:
            # Add context about user state if available
            context_addition = ""
            if emotion_analysis:
                context_addition = f"""
USER CONTEXT:
- Emotional state: {emotion_analysis.emotion.primary_emotion}
- Expertise level: {emotion_analysis.intent.technical_depth}
- Intent: {emotion_analysis.intent.intent_type}
- Specificity: {emotion_analysis.intent.specificity}
"""
            
            # Generate thinking process using LLM
            provider = get_llm_provider()
            thinking_prompt = self.thinking_prompt_template.format(
                user_query=user_query
            )
            
            if context:
                thinking_prompt += f"\nADDITIONAL CONTEXT:\n{context}\n"
            
            thinking_prompt += context_addition
            
            request = LLMRequest(
                messages=[
                    LLMMessage(role="system", content="You are an analytical AI that thinks deeply before responding."),
                    LLMMessage(role="user", content=thinking_prompt)
                ],
                temperature=0.7,  # Higher temperature for more diverse thinking
                max_tokens=2000,
            )
            
            response = await provider.generate(request)
            thinking_content = response.content
            
            # Parse the thinking process
            self._parse_thinking_response(thinking_content, thinking_process)
            
            # Determine if search is needed
            thinking_process.needs_search = self._assess_search_need(thinking_process)
            if thinking_process.needs_search:
                thinking_process.search_queries = self._generate_search_queries(thinking_process)
            
            # Calculate overall confidence
            thinking_process.confidence_score = self._calculate_confidence(thinking_process)
            
            # Generate final reasoning summary
            thinking_process.final_reasoning = self._generate_final_reasoning(thinking_process)
            
        except LLMProviderError as e:
            logger.warning("Thinking process generation failed: %s", e)
            # Fallback to basic thinking
            self._generate_fallback_thinking(thinking_process, user_query)
        except Exception as e:
            logger.exception("Unexpected error in thinking process: %s", e)
            self._generate_fallback_thinking(thinking_process, user_query)
        
        return thinking_process
    
    def _parse_thinking_response(self, content: str, thinking_process: ThinkingProcess):
        """Parse the LLM's thinking response into structured steps."""
        try:
            # Extract content between THINKING_PROCESS_START and THINKING_PROCESS_END
            if "THINKING_PROCESS_START" in content and "THINKING_PROCESS_END" in content:
                thinking_content = content.split("THINKING_PROCESS_START")[1].split("THINKING_PROCESS_END")[0].strip()
            else:
                thinking_content = content.strip()
            
            # Parse individual steps
            step_mappings = {
                "Problem Decomposition": ThinkingStepType.PROBLEM_DECOMPOSITION,
                "Contextual Analysis": ThinkingStepType.CONTEXTUAL_ANALYSIS,
                "Knowledge Retrieval": ThinkingStepType.KNOWLEDGE_RETRIEVAL,
                "Solution Formulation": ThinkingStepType.SOLUTION_FORMULATION,
                "Explanation Planning": ThinkingStepType.EXPLANATION_PLANNING,
                "Response Structuring": ThinkingStepType.RESPONSE_STRUCTURING,
                "Quality Check": ThinkingStepType.QUALITY_CHECK
            }
            
            current_step_type = None
            current_analysis = []
            current_confidence = 0.8
            current_alternatives = []
            
            for line in thinking_content.split('\n'):
                line = line.strip()
                
                # Check for step headers
                step_matched = False
                for step_name, step_type in step_mappings.items():
                    if f"[Step" in line and step_name in line:
                        # Save previous step if exists
                        if current_step_type and current_analysis:
                            thinking_process.add_step(
                                current_step_type,
                                ' '.join(current_analysis),
                                current_confidence,
                                current_alternatives
                            )
                        
                        # Start new step
                        current_step_type = step_type
                        current_analysis = []
                        current_confidence = 0.8
                        current_alternatives = []
                        step_matched = True
                        break
                
                if step_matched:
                    continue

                # Parse analysis content
                if line.startswith("Analysis:"):
                    current_analysis.append(line.replace("Analysis:", "").strip())
                elif line.startswith("Confidence:"):
                    try:
                        current_confidence = float(line.replace("Confidence:", "").strip())
                    except ValueError:
                        current_confidence = 0.8
                elif line.startswith("Alternatives:"):
                    alternatives_text = line.replace("Alternatives:", "").strip()
                    if alternatives_text:
                        current_alternatives = [alt.strip() for alt in alternatives_text.split(',')]
                elif current_step_type and line and not line.startswith('['):
                    current_analysis.append(line)
            
            # Don't forget the last step
            if current_step_type and current_analysis:
                thinking_process.add_step(
                    current_step_type,
                    ' '.join(current_analysis),
                    current_confidence,
                    current_alternatives
                )
            
            # If parsing failed, try to extract any structured content
            if not thinking_process.steps:
                # Try to create steps from the content even if format is different
                lines = thinking_content.split('\n')
                for i, line in enumerate(lines):
                    if line.strip() and len(line.strip()) > 20:  # Only substantial lines
                        step_type = list(ThinkingStepType)[min(i, len(ThinkingStepType)-1)]
                        thinking_process.add_step(
                            step_type,
                            line.strip(),
                            0.7
                        )
                        if len(thinking_process.steps) >= 3:  # Get at least 3 steps
                            break
                
            # If still no steps, add a simple step
            if not thinking_process.steps:
                thinking_process.add_step(
                    ThinkingStepType.PROBLEM_DECOMPOSITION,
                    thinking_content[:500],  # Limit length
                    0.7
                )
                
        except Exception as e:
            logger.exception("Error parsing thinking response: %s", e)
            # Fallback: add entire content as a single step
            thinking_process.add_step(
                ThinkingStepType.PROBLEM_DECOMPOSITION,
                content[:500],  # Limit length
                0.6
            )
    
    def _assess_search_need(self, thinking_process: ThinkingProcess) -> bool:
        """Determine if internet search is needed based on thinking process."""
        # Check if any step indicates uncertainty or need for current information
        for step in thinking_process.steps:
            if step.confidence < 0.6:
                return True
            if any(keyword in step.content.lower() for keyword in 
                   ['current', 'latest', 'recent', 'up to date', 'new', 'uncertain', 'might have changed']):
                return True
        return False
    
    def _generate_search_queries(self, thinking_process: ThinkingProcess) -> List[str]:
        """Generate search queries based on the thinking process."""
        queries = []
        
        # Extract key topics from the thinking process
        for step in thinking_process.steps:
            if step.step_type in [ThinkingStepType.KNOWLEDGE_RETRIEVAL, ThinkingStepType.SOLUTION_FORMULATION]:
                # Simple extraction of potential search terms
                words = step.content.split()
                # Look for technical terms or concepts
                for i, word in enumerate(words):
                    if len(word) > 5 and word.isalpha():  # Potential technical term
                        if i + 2 < len(words):
                            phrase = f"{word} {words[i+1]} {words[i++2]}"
                            queries.append(phrase)
        
        # Add query based on user's original question
        if thinking_process.user_query:
            queries.append(thinking_process.user_query)
        
        return list(set(queries[:5]))  # Return top 5 unique queries
    
    def _calculate_confidence(self, thinking_process: ThinkingProcess) -> float:
        """Calculate overall confidence from individual steps."""
        if not thinking_process.steps:
            return 0.5
        
        confidences = [step.confidence for step in thinking_process.steps]
        return sum(confidences) / len(confidences)
    
    def _generate_final_reasoning(self, thinking_process: ThinkingProcess) -> str:
        """Generate a concise summary of the reasoning."""
        if not thinking_process.steps:
            return "No structured thinking process available."
        
        reasoning_parts = []
        for step in thinking_process.steps:
            if step.step_type == ThinkingStepType.PROBLEM_DECOMPOSITION:
                reasoning_parts.append(f"Problem: {step.content[:100]}...")
            elif step.step_type == ThinkingStepType.SOLUTION_FORMULATION:
                reasoning_parts.append(f"Solution: {step.content[:100]}...")
            elif step.step_type == ThinkingStepType.QUALITY_CHECK:
                reasoning_parts.append(f"Quality: {step.content[:100]}...")
        
        return " | ".join(reasoning_parts)
    
    def _generate_fallback_thinking(self, thinking_process: ThinkingProcess, user_query: str):
        """Generate basic thinking when LLM is unavailable."""
        thinking_process.add_step(
            ThinkingStepType.PROBLEM_DECOMPOSITION,
            f"Analyzing user query: {user_query}",
            0.5
        )
        thinking_process.add_step(
            ThinkingStepType.SOLUTION_FORMULATION,
            "Formulating response based on available knowledge",
            0.5
        )
        thinking_process.confidence_score = 0.5
        thinking_process.final_reasoning = "Basic analysis without detailed thinking process"