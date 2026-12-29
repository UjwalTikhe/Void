from __future__ import annotations
import re
from typing import Optional
from .schemas import EmotionState, UserIntent, EmotionAnalysisResult

class EmotionAnalyzerService:
    """Analyzes user messages to detect emotional state and intent for better responses."""
    
    # Emotional cue patterns
    FRUSTRATION_PATTERNS = [
        r"this is (too )?hard", r"i don't understand", r"confusing", r"not working",
        r"stuck", r"frustrat", r"annoying", r"giving up", r"can't figure out",
        r"why doesn't this", r"what's wrong", r"help me", r"this makes no sense",
        r"i'm lost", r"too complicated", r"overwhelm", r"struggling", r"this sucks",
        r"terrible", r"useless", r"not helpful", r"wrong", r"incorrect", r"doesn't work"
    ]
    
    CONFUSION_PATTERNS = [
        r"i don't get", r"what do you mean", r"can you explain", r"not sure",
        r"unclear", r"confused", r"don't understand", r"what does", r"how does",
        r"why would", r"what's the point", r"i'm not following", r"explain differently",
        r"explain again", r"don't get it", r"hard to understand", r"difficult to follow"
    ]
    
    CONFIDENCE_PATTERNS = [
        r"i think", r"i believe", r"my understanding", r"i know", r"i understand",
        r"that makes sense", r"got it", r"i see", r"right", r"exactly", r"perfect",
        r"i get it", r"understood", r"clear", r"makes sense"
    ]
    
    CURIOSITY_PATTERNS = [
        r"can you tell me", r"i wonder", r"what if", r"how would", r"interested",
        r"would like to know", r"curious", r"tell me more", r"explain more",
        r"what can i do", r"what are my options", r"what else", r"interested in"
    ]
    
    OVERWHELM_PATTERNS = [
        r"too much", r"information overload", r"where do i start", r"don't know where to begin",
        r"so many options", r"too many choices", r"complex", r"complicated",
        r"totally lost", r"way too much", r"all so confusing", r"all this is confusing"
    ]
    
    # Intent patterns
    DIRECT_QUESTION_PATTERNS = [
        r"how do i", r"what is", r"which", r"can i", r"should i", r"how to",
        r"what's the (best|difference)", r"explain", r"show me"
    ]
    
    EXPLORATION_PATTERNS = [
        r"what can i do", r"what are my options", r"what else", r"other ways",
        r"alternatives", r"different approach", r"maybe try"
    ]
    
    CLARIFICATION_PATTERNS = [
        r"what do you mean", r"can you clarify", r"i don't understand", r"explain again",
        r"what does.*mean", r"why.*that"
    ]
    
    COMPLAINT_PATTERNS = [
        r"this is bad", r"not helpful", r"doesn't work", r"wrong", r"incorrect",
        r"this sucks", r"terrible", r"useless"
    ]
    
    HELP_REQUEST_PATTERNS = [
        r"help", r"assist", r"support", r"guide", r"show me the way",
        r"walk me through", r"step by step"
    ]
    
    # Technical depth indicators
    TECHNICAL_KEYWORDS = {
        "advanced": ["regression", "classification", "clustering", "algorithm", "model", "feature engineering", "hyperparameter", "cross-validation", "ensemble"],
        "intermediate": ["column", "row", "dataset", "clean", "transform", "analyze", "predict", "target", "feature"],
        "basic": ["data", "file", "information", "look at", "check", "see", "find", "show"]
    }

    _COMPILED_EMOTION = {
        "frustrated": tuple(re.compile(p) for p in FRUSTRATION_PATTERNS),
        "overwhelmed": tuple(re.compile(p) for p in OVERWHELM_PATTERNS),
        "confused": tuple(re.compile(p) for p in CONFUSION_PATTERNS),
        "curious": tuple(re.compile(p) for p in CURIOSITY_PATTERNS),
        "confident": tuple(re.compile(p) for p in CONFIDENCE_PATTERNS),
    }
    _COMPILED_INTENT = {
        "exploration": tuple(re.compile(p) for p in EXPLORATION_PATTERNS),
        "direct_question": tuple(re.compile(p) for p in DIRECT_QUESTION_PATTERNS),
        "help_request": tuple(re.compile(p) for p in HELP_REQUEST_PATTERNS),
        "clarification": tuple(re.compile(p) for p in CLARIFICATION_PATTERNS),
        "complaint": tuple(re.compile(p) for p in COMPLAINT_PATTERNS),
    }
    _QUESTION_WORDS_RE = re.compile(r"\b(what|how|why|which|when|where|who)\b")
    _SPECIFIC_DETAILS_RE = re.compile(r"\b(column|row|data|file|dataset|model|algorithm)\b")
    
    def analyze(self, message: str, conversation_history: list[str] = None) -> EmotionAnalysisResult:
        """Analyze user message for emotional state and intent."""
        message_lower = message.lower().strip()
        
        emotion = self._analyze_emotion(message_lower)
        intent = self._analyze_intent(message_lower)
        response_style = self._determine_response_style(emotion, intent)
        follow_up = self._suggest_follow_up(emotion, intent, message)
        
        return EmotionAnalysisResult(
            emotion=emotion,
            intent=intent,
            recommended_response_style=response_style,
            suggested_follow_up=follow_up
        )
    
    def _analyze_emotion(self, message: str) -> EmotionState:
        """Detect emotional state from message."""
        detected_cues = []
        emotion_scores = {
            "frustrated": 0.0,
            "confused": 0.0,
            "confident": 0.0,
            "curious": 0.0,
            "overwhelmed": 0.0,
            "neutral": 0.5
        }
        
        # Check for frustration (higher weight as it's a strong negative emotion)
        for pattern in self._COMPILED_EMOTION["frustrated"]:
            if pattern.search(message):
                emotion_scores["frustrated"] += 0.5
                detected_cues.append("frustration")
        
        # Check for overwhelm (high priority)
        for pattern in self._COMPILED_EMOTION["overwhelmed"]:
            if pattern.search(message):
                emotion_scores["overwhelmed"] += 0.6
                detected_cues.append("overwhelm")
        
        # Check for confusion
        for pattern in self._COMPILED_EMOTION["confused"]:
            if pattern.search(message):
                emotion_scores["confused"] += 0.4
                detected_cues.append("confusion")
        
        # Check for curiosity
        for pattern in self._COMPILED_EMOTION["curious"]:
            if pattern.search(message):
                emotion_scores["curious"] += 0.4
                detected_cues.append("curiosity")
        
        # Check for confidence
        for pattern in self._COMPILED_EMOTION["confident"]:
            if pattern.search(message):
                emotion_scores["confident"] += 0.3
                detected_cues.append("confidence")
        
        # Determine primary emotion (prioritize negative emotions)
        if emotion_scores["overwhelmed"] >= 0.6:
            primary_emotion = "overwhelmed"
        elif emotion_scores["frustrated"] >= 0.5:
            primary_emotion = "frustrated"
        elif emotion_scores["confused"] >= 0.4:
            primary_emotion = "confused"
        elif emotion_scores["curious"] >= 0.4:
            primary_emotion = "curious"
        elif emotion_scores["confident"] >= 0.3:
            primary_emotion = "confident"
        else:
            primary_emotion = "neutral"
        
        # Calculate confidence and urgency levels
        confidence_level = 1.0 - (emotion_scores["confused"] + emotion_scores["frustrated"] + emotion_scores["overwhelmed"])
        confidence_level = max(0.0, min(1.0, confidence_level))
        
        urgency_level = emotion_scores["frustrated"] + emotion_scores["overwhelmed"]
        urgency_level = max(0.0, min(1.0, urgency_level))
        
        return EmotionState(
            primary_emotion=primary_emotion,
            confidence_level=confidence_level,
            urgency_level=urgency_level,
            needs_encouragement=emotion_scores["frustrated"] > 0.2 or emotion_scores["overwhelmed"] > 0.2,
            needs_simplification=emotion_scores["confused"] > 0.2 or emotion_scores["overwhelmed"] > 0.2,
            detected_cues=detected_cues
        )
    
    def _analyze_intent(self, message: str) -> UserIntent:
        """Detect user intent from message."""
        intent_scores = {
            "direct_question": 0.0,
            "exploration": 0.0,
            "clarification": 0.0,
            "complaint": 0.0,
            "help_request": 0.0,
            "casual_chat": 0.0
        }
        
        # Check for exploration (higher priority for beginners)
        for pattern in self._COMPILED_INTENT["exploration"]:
            if pattern.search(message):
                intent_scores["exploration"] += 0.5
        
        # Check for direct questions
        for pattern in self._COMPILED_INTENT["direct_question"]:
            if pattern.search(message):
                intent_scores["direct_question"] += 0.4
        
        # Check for help requests (high priority for beginners)
        for pattern in self._COMPILED_INTENT["help_request"]:
            if pattern.search(message):
                intent_scores["help_request"] += 0.5
        
        # Check for clarification
        for pattern in self._COMPILED_INTENT["clarification"]:
            if pattern.search(message):
                intent_scores["clarification"] += 0.4
        
        # Check for complaints
        for pattern in self._COMPILED_INTENT["complaint"]:
            if pattern.search(message):
                intent_scores["complaint"] += 0.5
        
        # Determine primary intent (prioritize help requests and exploration)
        if intent_scores["help_request"] >= 0.5:
            intent_type = "help_request"
        elif intent_scores["exploration"] >= 0.5:
            intent_type = "exploration"
        elif intent_scores["complaint"] >= 0.5:
            intent_type = "complaint"
        elif intent_scores["clarification"] >= 0.4:
            intent_type = "clarification"
        elif intent_scores["direct_question"] >= 0.4:
            intent_type = "direct_question"
        else:
            intent_type = "casual_chat"
        
        # Determine specificity
        question_words = len(self._QUESTION_WORDS_RE.findall(message))
        specific_details = len(self._SPECIFIC_DETAILS_RE.findall(message))
        
        if question_words >= 2 and specific_details >= 1:
            specificity = "very_specific"
        elif question_words >= 1 or specific_details >= 1:
            specificity = "somewhat_specific"
        elif len(message.split()) > 10:
            specificity = "vague"
        else:
            specificity = "very_vague"
        
        # Determine technical depth
        technical_depth = "none"
        for level, keywords in self.TECHNICAL_KEYWORDS.items():
            if any(kw in message for kw in keywords):
                if level == "advanced":
                    technical_depth = "advanced"
                    break
                elif level == "intermediate" and technical_depth != "advanced":
                    technical_depth = "intermediate"
                elif level == "basic" and technical_depth == "none":
                    technical_depth = "basic"
        
        # Identify missing information
        missing_info = []
        if specificity in ["vague", "very_vague"]:
            missing_info.append("specific question or goal")
        if technical_depth == "none":
            missing_info.append("context about what they want to do with the data")
        if "dataset" not in message and "data" not in message:
            missing_info.append("reference to their dataset or data")
        
        return UserIntent(
            intent_type=intent_type,
            specificity=specificity,
            technical_depth=technical_depth,
            topic_area=self._detect_topic_area(message),
            missing_information=missing_info
        )
    
    def _detect_topic_area(self, message: str) -> Optional[str]:
        """Detect the general topic area of the user's question."""
        topic_keywords = {
            "data_cleaning": ["clean", "missing", "duplicate", "outlier", "fix", "correct"],
            "model_selection": ["model", "algorithm", "approach", "method", "technique"],
            "result_interpretation": ["result", "output", "mean", "understand", "interpret"],
            "data_exploration": ["explore", "look at", "see", "find", "discover", "analyze"],
            "prediction": ["predict", "forecast", "estimate", "future"]
        }
        
        for topic, keywords in topic_keywords.items():
            if any(kw in message for kw in keywords):
                return topic
        return None
    
    def _determine_response_style(self, emotion: EmotionState, intent: UserIntent) -> str:
        """Determine the best response style based on emotion and intent."""
        if emotion.primary_emotion == "frustrated" or emotion.urgency_level > 0.6:
            return "empathetic"
        if emotion.primary_emotion == "overwhelmed" or emotion.needs_simplification:
            return "educational"
        if emotion.needs_encouragement:
            return "encouraging"
        if intent.technical_depth == "advanced":
            return "technical"
        if intent.intent_type == "casual_chat":
            return "casual"
        return "educational"
    
    def _suggest_follow_up(self, emotion: EmotionState, intent: UserIntent, original_message: str) -> Optional[str]:
        """Suggest a follow-up question to better help the user."""
        if intent.specificity in ["vague", "very_vague"]:
            if emotion.primary_emotion == "overwhelmed":
                return "Would you like me to break this down into smaller steps?"
            else:
                return "Could you tell me more about what you're trying to achieve with your data?"
        
        if emotion.primary_emotion == "confused":
            return "Would you like me to explain this using a simple analogy?"
        
        if emotion.primary_emotion == "frustrated":
            return "Let's try a different approach - what specific part is giving you trouble?"
        
        if intent.missing_information:
            return f"To help you better, could you tell me more about {', '.join(intent.missing_information)}?"
        
        return None
