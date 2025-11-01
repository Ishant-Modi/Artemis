"""
Tavily Search API Tool for Phi Framework
Tavily is designed specifically for AI agents and provides comprehensive search results
with better rate limits than DuckDuckGo.
"""
import os
import json
import requests
from typing import Optional
from phi.tools.toolkit import Toolkit


class TavilySearch(Toolkit):
    """Tavily Search tool with comprehensive results for AI research."""
    
    def __init__(self, api_key: Optional[str] = None, max_results: int = 20):
        super().__init__(name="tavily_search")
        api_key_value = api_key or os.getenv("TAVILY_API_KEY")
        if not api_key_value:
            raise ValueError("TAVILY_API_KEY is required. Get one at https://tavily.com")
        self.api_key = api_key_value
        self.api_url = "https://api.tavily.com/search"
        self.max_results = max_results  # Tavily allows up to 20 results
    
    def search(self, query: str, max_results: Optional[int] = None, search_depth: str = "advanced") -> str:
        """
        Search the web using Tavily API. Returns comprehensive, structured results.
        
        Args:
            query: The search query string
            max_results: Maximum number of results (defaults to instance max_results)
            search_depth: "basic" for faster results or "advanced" for deeper research (default: "advanced")
            
        Returns:
            JSON string containing search results with content, URLs, and metadata
        """
        try:
            num_results = max_results or self.max_results
            
            # Make API request directly - use advanced depth for comprehensive research
            payload = {
                "api_key": self.api_key,
                "query": query,
                "search_depth": search_depth,  # Use "advanced" for deeper, more comprehensive results
                "max_results": min(num_results, 20),  # Tavily max is 20
                "include_answer": True,
                "include_raw_content": False,  # Set to False to avoid rate limits
                "include_domains": [],
                "exclude_domains": []
            }
            
            response = requests.post(self.api_url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Format results for better readability
            search_results = data.get("results", [])
            if not isinstance(search_results, list):
                search_results = []
            
            results = {
                "query": query,
                "answer": data.get("answer", "") or "",
                "results": [],
                "total_results": len(search_results)
            }
            
            for result in search_results:
                if not isinstance(result, dict):
                    continue
                formatted_result = {
                    "title": result.get("title", "") or "",
                    "url": result.get("url", "") or "",
                    "content": (result.get("content", "") or "")[:800],  # Increased content length for more detail
                    "score": result.get("score", 0) or 0,
                    "published_date": result.get("published_date", "") or "",
                }
                results["results"].append(formatted_result)
            
            return json.dumps(results, indent=2)
        
        except Exception as e:
            error_msg = f"Tavily search error: {str(e)}"
            print(f"ERROR: {error_msg}")
            # Return empty results instead of raising to allow fallback
            return json.dumps({
                "query": query,
                "answer": "",
                "results": [],
                "error": error_msg,
                "total_results": 0
            }, indent=2)

