"""Ollama AI service for intent detection and query understanding.

Integrates with local Ollama instance at http://localhost:11434
Model: qwen3:4b

This service is responsible for:
- Intent detection
- Query understanding
- Entity extraction
- Search parameter generation

It does NOT search restaurant data. That is handled by the database service.
"""

import json
import logging
import re
import hashlib
import asyncio
from typing import Optional, Dict, List

import aiohttp

logger = logging.getLogger(__name__)

OLLAMA_BASE = "http://localhost:11434"
OLLAMA_MODEL = "qwen3:4b"
OLLAMA_TIMEOUT = 60  # seconds

# In-memory intent cache (key: md5 of query → parsed intent dict)
_intent_cache: Dict[str, dict] = {}

# ─────────────────────────────────────────────────────────────
# Prompt template — always forces JSON output, no explanation
# ─────────────────────────────────────────────────────────────
INTENT_PROMPT = """/no_think
You are a food search intent extractor for an Indonesian food recommendation app called Flavio AI.

Extract search parameters from the user query below and return ONLY a valid JSON object.
Never return any explanation, never return markdown, never return natural language text.
Only return the JSON object and nothing else.

User query: "{query}"

Return a JSON object with exactly these fields (use null if not mentioned):
{{
  "intent": "food_search",
  "menu": <food or drink name as string, or null>,
  "category": <category like "pedas","manis","seafood","soto","ayam","bebek","kopi", or null>,
  "price": <"murah" or "sedang" or "mahal" or null>,
  "location": <city name like "purwokerto" or "nearby" or null>,
  "sort": <"rating" or "price_asc" or "popular" or null>,
  "keywords": <array of important search terms extracted from the query>
}}

Examples:
- "ayam geprek pedas murah" → {{"intent":"food_search","menu":"ayam geprek","category":"pedas","price":"murah","location":null,"sort":"price_asc","keywords":["ayam geprek","pedas"]}}
- "sate ayam purwokerto" → {{"intent":"food_search","menu":"sate ayam","category":null,"price":null,"location":"purwokerto","sort":"popular","keywords":["sate ayam","purwokerto"]}}
- "kopi enak rating tinggi" → {{"intent":"food_search","menu":"kopi","category":null,"price":null,"location":null,"sort":"rating","keywords":["kopi"]}}
- "bakso murah dekat sini" → {{"intent":"food_search","menu":"bakso","category":null,"price":"murah","location":"nearby","sort":"price_asc","keywords":["bakso"]}}

JSON only:"""


class OllamaService:
    """Service for Ollama LLM integration — intent extraction only."""

    @staticmethod
    def _cache_key(query: str) -> str:
        """Generate cache key for a query."""
        return hashlib.md5(query.lower().strip().encode()).hexdigest()

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """
        Extract JSON from Ollama response.
        Handles qwen3 <think>...</think> tags and markdown code blocks.
        """
        # Remove <think>...</think> blocks (qwen3 thinking mode)
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        # Remove markdown code fences
        text = re.sub(r"```(?:json)?\s*", "", text)
        text = text.strip()
        # Find first JSON object in text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError as e:
                logger.warning(f"[Ollama] JSON parse error: {e}")
        return None

    @classmethod
    def _fallback_intent(cls, query: str) -> dict:
        """Simple keyword-based fallback when Ollama is unavailable."""
        q = query.lower()
        sort = "popular"
        price = None
        if any(w in q for w in ["murah", "hemat", "terjangkau"]):
            sort = "price_asc"
            price = "murah"
        elif any(w in q for w in ["rating", "terbaik", "enak", "top"]):
            sort = "rating"
        return {
            "intent": "food_search",
            "menu": query,
            "category": None,
            "price": price,
            "location": None,
            "sort": sort,
            "keywords": query.split(),
            "_source": "fallback",
        }

    @classmethod
    async def health_check(cls) -> bool:
        """Check if Ollama is reachable."""
        try:
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{OLLAMA_BASE}/api/tags") as resp:
                    return resp.status == 200
        except Exception:
            return False

    @classmethod
    async def extract_intent(cls, query: str) -> dict:
        """
        Extract search intent from user query using Ollama qwen3:4b.

        Returns a dict with keys: intent, menu, category, price, location, sort, keywords.
        Falls back to keyword-based extraction if Ollama is unavailable.
        """
        if not query or not query.strip():
            return cls._fallback_intent(query or "")

        cache_key = cls._cache_key(query)
        if cache_key in _intent_cache:
            logger.info(f"[Ollama] Cache hit for query: '{query}'")
            return _intent_cache[cache_key]

        prompt = INTENT_PROMPT.format(query=query)

        try:
            timeout = aiohttp.ClientTimeout(total=OLLAMA_TIMEOUT)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                payload = {
                        "model": OLLAMA_MODEL,
                        "prompt": prompt,
                        "stream": False,
                        "format": "json",
                        "options": {
                            "temperature": 0,
                            "num_predict": 128,
                            "num_ctx": 2048
                        }
                }
                logger.info(f"[Ollama] Sending intent request for: '{query}'")
                async with session.post(
                    f"{OLLAMA_BASE}/api/generate",
                    json=payload,
                ) as resp:
                    if resp.status != 200:
                        logger.warning(f"[Ollama] Non-200 response: {resp.status}")
                        return cls._fallback_intent(query)

                    data = await resp.json()
                    logger.info("=" * 50)
                    logger.info(f"[Ollama] FULL RESPONSE:")
                    logger.info(data)
                    logger.info("=" * 50)

                    raw_response = data.get("response", "")

                    if not raw_response:
                        raw_response = data.get("thinking", "")

                    logger.info(f"[Ollama] Raw: {raw_response[:300]}")

                    parsed = cls._extract_json(raw_response)
                    if parsed:
                        # Merge with fallback defaults for safety
                        fallback = cls._fallback_intent(query)
                        result = {**fallback, **parsed, "_source": "ollama"}
                        # Ensure keywords is a list
                        if not isinstance(result.get("keywords"), list):
                            result["keywords"] = [query]
                        _intent_cache[cache_key] = result
                        logger.info(f"[Ollama] Intent result: {result}")
                        return result
                    else:
                        logger.warning("[Ollama] Failed to parse JSON response — using fallback")
                        return cls._fallback_intent(query)

        except asyncio.TimeoutError:
            logger.warning(f"[Ollama] Timeout after {OLLAMA_TIMEOUT}s — using fallback")
            return cls._fallback_intent(query)
        except aiohttp.ClientConnectorError:
            logger.warning("[Ollama] Connection refused — Ollama not running, using fallback")
            return cls._fallback_intent(query)
        except Exception as e:
            logger.error(f"[Ollama] Unexpected error: {e}")
            return cls._fallback_intent(query)

    @classmethod
    def clear_cache(cls) -> int:
        """Clear the intent cache. Returns number of entries cleared."""
        count = len(_intent_cache)
        _intent_cache.clear()
        return count
