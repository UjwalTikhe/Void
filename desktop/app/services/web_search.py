"""Web lookup and domain entity resolver used by the assistant.

1. Searches the web for factual context, geographic entities and domain terms.
2. Resolves regional, industry and categorical subsets (e.g. 'North East Indian states').
3. Falls back to a bundled reference list when offline.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from typing import Any, Optional

LOGGER = logging.getLogger("datamentor.web_search")

# Embedded High-Precision Domain Knowledge for instant, zero-lag entity resolution
DOMAIN_ENTITIES: dict[str, dict[str, Any]] = {
    "north east indian states": {
        "title": "North Eastern Region of India",
        "entities": [
            "Arunachal Pradesh",
            "Assam",
            "Manipur",
            "Meghalaya",
            "Mizoram",
            "Nagaland",
            "Sikkim",
            "Tripura",
        ],
        "summary": "North East India comprises 8 states often referred to as the 'Eight Sisters' (including Sikkim): Arunachal Pradesh, Assam, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim, and Tripura. These states share international borders and have distinct geographic and cultural profiles.",
    },
    "north indian states": {
        "title": "Northern Region of India",
        "entities": [
            "Himachal Pradesh",
            "Punjab",
            "Haryana",
            "Uttarakhand",
            "Uttar Pradesh",
            "Delhi",
            "Jammu and Kashmir",
            "Ladakh",
            "Chandigarh",
        ],
        "summary": "North India encompasses Jammu & Kashmir, Ladakh, Himachal Pradesh, Punjab, Haryana, Uttarakhand, Uttar Pradesh, and the union territories of Delhi and Chandigarh.",
    },
    "south indian states": {
        "title": "Southern Region of India",
        "entities": [
            "Andhra Pradesh",
            "Karnataka",
            "Kerala",
            "Tamil Nadu",
            "Telangana",
            "Puducherry",
            "Goa",
        ],
        "summary": "South India comprises the peninsula states of Andhra Pradesh, Karnataka, Kerala, Tamil Nadu, and Telangana, along with Goa and Puducherry.",
    },
    "west indian states": {
        "title": "Western Region of India",
        "entities": ["Maharashtra", "Gujarat", "Goa", "Rajasthan"],
        "summary": "Western India primarily consists of Maharashtra, Gujarat, Goa, and Rajasthan.",
    },
    "east indian states": {
        "title": "Eastern Region of India",
        "entities": ["West Bengal", "Bihar", "Jharkhand", "Odisha"],
        "summary": "Eastern India includes West Bengal, Bihar, Jharkhand, and Odisha.",
    },
    "brics countries": {
        "title": "BRICS Nations",
        "entities": ["Brazil", "Russia", "India", "China", "South Africa", "Egypt", "Ethiopia", "Iran", "United Arab Emirates"],
        "summary": "BRICS is an intergovernmental organization comprising major emerging national economies.",
    },
    "g7 countries": {
        "title": "G7 Nations",
        "entities": ["Canada", "France", "Germany", "Italy", "Japan", "United Kingdom", "United States"],
        "summary": "The Group of Seven (G7) is an informal grouping of advanced industrialized democracies.",
    },
}


class WebSearchService:
    """Provides live web search and domain entity grounding for the AI Companion."""

    @classmethod
    def search_live(cls, query: str, timeout_sec: float = 2.5) -> Optional[dict[str, Any]]:
        """Perform a live search using DuckDuckGo and Wikipedia APIs."""
        q_clean = query.strip()
        if not q_clean:
            return None

        # 1. Try DuckDuckGo Instant Answer API
        try:
            encoded = urllib.parse.quote_plus(q_clean)
            url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "DataMentorAI/1.0 (Educational Data Science Assistant)"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                abstract = data.get("AbstractText", "").strip()
                heading = data.get("Heading", "").strip()
                related = data.get("RelatedTopics", [])

                entities: list[str] = []
                for item in related[:6]:
                    if isinstance(item, dict) and "Text" in item:
                        text = item["Text"]
                        # Extract leading title before dash
                        m = re.match(r"^([^–\-:]+)", text)
                        if m:
                            entities.append(m.group(1).strip())

                if abstract:
                    return {
                        "title": heading or q_clean,
                        "summary": abstract,
                        "entities": entities,
                        "source": "live_web (DuckDuckGo)",
                    }
        except Exception as exc:
            LOGGER.debug("DuckDuckGo instant search bypassed: %s", exc)

        # 2. Try Wikipedia Search API
        try:
            url = (
                f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch="
                f"{urllib.parse.quote_plus(q_clean)}&utf8=&format=json"
            )
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "DataMentorAI/1.0 (Educational Data Science Assistant)"},
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                search_results = data.get("query", {}).get("search", [])
                if search_results:
                    top = search_results[0]
                    title = top.get("title", "")
                    snippet = re.sub(r"<[^>]+>", "", top.get("snippet", "")).strip()
                    entities = [r.get("title", "") for r in search_results[1:6] if r.get("title")]
                    return {
                        "title": title,
                        "summary": snippet,
                        "entities": entities,
                        "source": "live_web (Wikipedia)",
                    }
        except Exception as exc:
            LOGGER.debug("Wikipedia search bypassed: %s", exc)

        return None

    @classmethod
    def resolve_domain_or_search(cls, query: str) -> dict[str, Any]:
        """Resolve domain entities either via local high-speed index or live web search."""
        q_lower = query.lower()

        # Check local domain knowledge index first for fast resolution
        for key, info in DOMAIN_ENTITIES.items():
            if key in q_lower or any(p in q_lower for p in key.split()):
                # Key matches query
                if all(w in q_lower for w in key.split() if w not in ("indian", "states", "countries")):
                    return {
                        "title": info["title"],
                        "summary": info["summary"],
                        "entities": list(info["entities"]),
                        "source": "knowledge_base",
                    }

        # Otherwise try live web search
        live_res = cls.search_live(query)
        if live_res and live_res.get("summary"):
            return live_res

        # Fallback keyword match
        if "north east" in q_lower:
            info = DOMAIN_ENTITIES["north east indian states"]
            return {
                "title": info["title"],
                "summary": info["summary"],
                "entities": list(info["entities"]),
                "source": "knowledge_base",
            }
        if "south" in q_lower and ("state" in q_lower or "india" in q_lower):
            info = DOMAIN_ENTITIES["south indian states"]
            return {
                "title": info["title"],
                "summary": info["summary"],
                "entities": list(info["entities"]),
                "source": "knowledge_base",
            }

        return {
            "title": query,
            "summary": f"Information regarding '{query}'",
            "entities": [],
            "source": "general_knowledge",
        }
