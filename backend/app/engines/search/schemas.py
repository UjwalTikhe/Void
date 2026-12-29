from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class SearchResult(BaseModel):
    """Individual search result."""
    title: str
    url: str
    snippet: str
    source: str
    relevance_score: float
    published_date: Optional[datetime] = None

class SearchResponse(BaseModel):
    """Complete search response."""
    query: str
    results: List[SearchResult]
    total_results: int
    search_time: float
    timestamp: datetime
    
    def get_top_snippets(self, limit: int = 3) -> List[str]:
        """Get top snippets for quick context."""
        return [result.snippet for result in self.results[:limit]]
    
    def get_combined_context(self, max_length: int = 1000) -> str:
        """Combine snippets into a single context string."""
        context = "Search Results:\n"
        for i, result in enumerate(self.results[:5], 1):
            context += f"{i}. {result.title}\n"
            context += f"   {result.snippet}\n"
            context += f"   Source: {result.url}\n\n"
        
        if len(context) > max_length:
            context = context[:max_length] + "..."
        
        return context