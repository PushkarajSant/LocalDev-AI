"""
Web Search Tool — Enables the agent to query the internet via DuckDuckGo.
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import Field

try:
    from duckduckgo_search import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False

from tools.base import Tool, ToolResult

logger = logging.getLogger(__name__)


class WebSearchTool(Tool):
    """Tool for searching the web."""

    name: str = "search_web"
    description: str = (
        "Search the internet for up-to-date information, documentation, or tutorials. "
        "Use this when you don't know the answer to something or need specific syntax details. "
        "Returns descriptions of the top 3-5 search results."
    )
    retryable: bool = True

    # Schema fields
    query: str = Field(..., description="The search query to look up on the internet.")
    max_results: int = Field(3, description="Maximum number of results to return (default 3, max 5).")

    async def execute(self, query: str, max_results: int = 3, **kwargs: Any) -> ToolResult:
        """Execute the web search.

        Args:
            query: The search query.
            max_results: Number of results to fetch.

        Returns:
            ToolResult containing formatted search results.
        """
        if not HAS_DDGS:
            return ToolResult(
                success=False,
                output="The duckduckgo-search package is not installed. Please add it to requirements.txt."
            )

        try:
            max_results = min(max_results, 5)  # Cap at 5 to keep context window small
            logger.info("Searching web for: '%s' (max %d)", query, max_results)
            
            # DDGS is synchronous by default, but lightweight enough for this script
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
            
            if not results:
                return ToolResult(
                    success=True,
                    output=f"No results found for query: '{query}'"
                )
                
            formatted_out = f"Search Results for '{query}':\n"
            for i, res in enumerate(results, 1):
                formatted_out += f"{i}. {res.get('title', 'No Title')}\n"
                formatted_out += f"   Snippet: {res.get('body', 'No snippet')}\n"
                formatted_out += f"   URL: {res.get('href', 'No URL')}\n\n"
                
            return ToolResult(success=True, output=formatted_out.strip())
            
        except Exception as e:
            logger.error("Web search failed: %s", e)
            return ToolResult(
                success=False,
                output=f"Failed to perform web search: {str(e)}"
            )
