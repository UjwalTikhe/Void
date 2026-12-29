from __future__ import annotations
import logging
import asyncio
from typing import List, Optional
from datetime import datetime
import httpx
from .schemas import SearchResult, SearchResponse

logger = logging.getLogger(__name__)

class SearchService:
    """Service for performing internet searches to augment AI knowledge."""
    
    def __init__(self):
        # Using DuckDuckGo for free, privacy-focused search
        self.search_api_url = "https://api.duckduckgo.com/"
        self.timeout = 10.0
    
    async def search(self, query: str, max_results: int = 5) -> SearchResponse:
        """Perform an internet search and return results."""
        start_time = datetime.now()
        
        try:
            # Using DuckDuckGo Instant Answer API
            params = {
                "q": query,
                "format": "json",
                "no_html": 1,
                "skip_disambig": 0
            }
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(self.search_api_url, params=params)
                response.raise_for_status()
                data = response.json()
            
            # Parse DuckDuckGo response
            results = self._parse_duckduckgo_response(data, query)

            search_time = (datetime.now() - start_time).total_seconds()
            
            return SearchResponse(
                query=query,
                results=results[:max_results],
                total_results=len(results),
                search_time=search_time,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            logger.warning("Search failed for query '%s': %s", query, e)
            # Return empty results on failure
            return SearchResponse(
                query=query,
                results=[],
                total_results=0,
                search_time=(datetime.now() - start_time).total_seconds(),
                timestamp=datetime.now()
            )
    
    def _parse_duckduckgo_response(self, data: dict, query: str) -> List[SearchResult]:
        """Parse DuckDuckGo API response into search results."""
        results = []
        
        # Extract abstract if available
        if data.get("Abstract"):
            results.append(SearchResult(
                title=data.get("Heading", query),
                url=data.get("AbstractURL", ""),
                snippet=data.get("Abstract", ""),
                source="DuckDuckGo",
                relevance_score=0.9
            ))
        
        # Extract related topics
        for topic in data.get("RelatedTopics", [])[:5]:
            if isinstance(topic, dict) and topic.get("Text") and topic.get("FirstURL"):
                results.append(SearchResult(
                    title=topic.get("Text", "").split(" - ")[0],
                    url=topic.get("FirstURL", ""),
                    snippet=topic.get("Text", ""),
                    source="DuckDuckGo",
                    relevance_score=0.7
                ))
        
        return results
    
    async def multi_search(self, queries: List[str], max_results_per_query: int = 3) -> List[SearchResponse]:
        """Perform multiple searches concurrently."""
        tasks = [self.search(query, max_results_per_query) for query in queries]
        return await asyncio.gather(*tasks, return_exceptions=True)
