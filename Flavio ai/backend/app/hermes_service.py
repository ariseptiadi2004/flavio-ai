"""Hermes AI service for intent detection and query understanding.

API Base URL : https://hermes.ai.unturf.com/v1
Model        : adamo1139/Hermes-3-Llama-3.1-8B-FP8-Dynamic
Protocol     : OpenAI-compatible chat completions

Responsibilities (ONLY):
- Receive a natural language query string
- Return a structured JSON intent object
- Never search the database
- Never recommend restaurants
- Never rank results
- Never answer conversationally

Output schema:
{
  "intent":      "restaurant_search" | "menu_search" | "recommendation",
  "restaurant":  <string | null>,
  "menu":        <string | null>,
  "budget":      "cheap" | "medium" | "expensive" | null,
  "location":    <string | null>,
  "search_tags": [<string>, ...]
}
"""

import json
import logging
import re
import hashlib
import asyncio
from typing import Optional, Dict, List

import aiohttp

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# Hermes endpoint config (no API key required — open endpoint)
# ─────────────────────────────────────────────────────────────
HERMES_BASE     = "https://hermes.ai.unturf.com/v1"
HERMES_MODEL    = "adamo1139/Hermes-3-Llama-3.1-8B-FP8-Dynamic"
HERMES_TIMEOUT  = 60   # seconds
HERMES_MAX_TOKENS = 256

# In-memory intent cache  (md5(query) → intent dict)
_intent_cache: Dict[str, dict] = {}

# ─────────────────────────────────────────────────────────────
# System prompt — strict JSON only, never conversational
# ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """\
You are a food search intent extractor for Flavio AI, an Indonesian food recommendation app.

Your ONLY job is to convert the user's natural language input into a structured JSON object.
Never explain. Never add markdown. Never chat. Return ONLY the raw JSON object and nothing else.

Output schema (use null when a field is not mentioned):
{
  "intent":      "restaurant_search" | "menu_search" | "recommendation",
  "restaurant":  <restaurant name as string, or null>,
  "menu":        <food or drink name as string, or null>,
  "budget":      "cheap" | "medium" | "expensive" | null,
  "location":    <city or area name as string, or null>,
  "search_tags": [<array of relevant food/drink/category tags>]
}

Intent rules:
- Use "restaurant_search"  when the user mentions a specific restaurant brand (e.g. KFC, Starbucks, McD).
- Use "menu_search"        when the user mentions a specific food or drink item.
- Use "recommendation"     when the user expresses a mood, weather, feeling, or vague craving.

Budget rules:
- "cheap"     → murah, hemat, terjangkau
- "medium"    → sedang, biasa
- "expensive" → mahal, premium, mewah

Search tag rules:
- For mood/weather/feeling queries, expand into related food/drink tags in English or Indonesian.
- For direct food queries, include the food name and related synonyms.
- For restaurant queries, leave search_tags as [].

Examples:

Input: "Cari KFC"
Output: {"intent":"restaurant_search","restaurant":"KFC","menu":null,"budget":null,"location":null,"search_tags":[]}

Input: "Aku mau bakso"
Output: {"intent":"menu_search","restaurant":null,"menu":"bakso","budget":null,"location":null,"search_tags":["bakso"]}

Input: "Aku mau pizza murah"
Output: {"intent":"menu_search","restaurant":null,"menu":"pizza","budget":"cheap","location":null,"search_tags":["pizza"]}

Input: "Hari ini panas banget"
Output: {"intent":"recommendation","restaurant":null,"menu":null,"budget":null,"location":null,"search_tags":["drink","juice","bubble_tea","ice_cream","dessert","es","jus"]}

Input: "Lagi hujan"
Output: {"intent":"recommendation","restaurant":null,"menu":null,"budget":null,"location":null,"search_tags":["bakso","soto","mie","coffee","tea","wedang"]}

Input: "Aku haus"
Output: {"intent":"recommendation","restaurant":null,"menu":null,"budget":null,"location":null,"search_tags":["drink","minuman","es","jus"]}

Input: "Cari kopi dekat UNSOED"
Output: {"intent":"menu_search","restaurant":null,"menu":"kopi","budget":null,"location":"UNSOED","search_tags":["coffee","drink","kopi"]}

Input: "Ngantuk banget butuh kafein"
Output: {"intent":"recommendation","restaurant":null,"menu":null,"budget":null,"location":null,"search_tags":["kopi","coffee","espresso","americano","cappuccino"]}

JSON only:\
"""


class HermesService:
    """Service for Hermes LLM integration — intent extraction only."""

    # ── Helpers ────────────────────────────────────────────────

    @staticmethod
    def _cache_key(query: str) -> str:
        return hashlib.md5(query.lower().strip().encode()).hexdigest()

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """
        Extract the first valid JSON object from Hermes response text.
        Strips markdown fences and stray whitespace.
        """
        # Strip markdown code fences
        text = re.sub(r"```(?:json)?\s*", "", text)
        text = re.sub(r"```", "", text)
        text = text.strip()

        # Find first balanced JSON object
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError as exc:
                logger.warning(f"[Hermes] JSON parse error: {exc} — raw: {text[:200]}")
        return None

    @classmethod
    def _normalize_intent(cls, raw: dict, query: str) -> dict:
        """
        Ensure the intent dict always has all required keys with correct types.
        Coerces or fills missing fields safely.
        """
        valid_intents = {"restaurant_search", "menu_search", "recommendation"}
        intent = raw.get("intent", "recommendation")
        if intent not in valid_intents:
            intent = "recommendation"

        search_tags = raw.get("search_tags", [])
        if not isinstance(search_tags, list):
            search_tags = []

        budget = raw.get("budget")
        if budget not in ("cheap", "medium", "expensive", None):
            budget = None

        return {
            "intent":      intent,
            "restaurant":  raw.get("restaurant"),
            "menu":        raw.get("menu"),
            "budget":      budget,
            "location":    raw.get("location"),
            "search_tags": search_tags,
            "_source":     "hermes",
        }

    @classmethod
    def _fallback_intent(cls, query: str) -> dict:
        """
        Keyword-based fallback when Hermes is unreachable.
        Produces the same schema as the Hermes output.
        """
        q = query.lower()

        # Detect restaurant intent by common brand names
        restaurant_keywords = [
            "kfc", "mcd", "mcdonalds", "starbucks", "pizza hut",
            "burger king", "hokben", "a&w", "domino", "subway",
        ]
        for brand in restaurant_keywords:
            if brand in q:
                return {
                    "intent":      "restaurant_search",
                    "restaurant":  brand.upper() if brand in ("kfc", "mcd") else brand.title(),
                    "menu":        None,
                    "budget":      None,
                    "location":    None,
                    "search_tags": [],
                    "_source":     "fallback",
                }

        # Detect budget
        budget = None
        if any(w in q for w in ["murah", "hemat", "terjangkau"]):
            budget = "cheap"
        elif any(w in q for w in ["mahal", "premium", "mewah"]):
            budget = "expensive"

        # Mood/weather → recommendation
        mood_keywords = [
            "panas", "dingin", "hujan", "haus", "lapar", "ngantuk",
            "capek", "lelah", "bosen", "galau", "badmood", "happy",
            "santai", "nongkrong", "kerja", "belajar",
        ]
        for mood in mood_keywords:
            if mood in q:
                return {
                    "intent":      "recommendation",
                    "restaurant":  None,
                    "menu":        None,
                    "budget":      budget,
                    "location":    None,
                    "search_tags": [mood],
                    "_source":     "fallback",
                }

        # Default: treat as menu search
        words = [w for w in query.split() if len(w) > 2]
        return {
            "intent":      "menu_search",
            "restaurant":  None,
            "menu":        query.strip(),
            "budget":      budget,
            "location":    None,
            "search_tags": words[:5],
            "_source":     "fallback",
        }

    # ── Public API ─────────────────────────────────────────────

    @classmethod
    async def health_check(cls) -> bool:
        """Check if Hermes API is reachable."""
        try:
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{HERMES_BASE}/models") as resp:
                    return resp.status == 200
        except Exception:
            return False

    @classmethod
    async def extract_intent(cls, query: str) -> dict:
        """
        Extract search intent from natural language query using Hermes.

        Returns a dict with keys:
            intent, restaurant, menu, budget, location, search_tags, _source

        Falls back to keyword-based extraction if Hermes is unreachable.
        """
        if not query or not query.strip():
            return cls._fallback_intent(query or "")

        cache_key = cls._cache_key(query)
        if cache_key in _intent_cache:
            logger.info(f"[Hermes] Cache hit for query: '{query}'")
            return _intent_cache[cache_key]

        try:
            timeout = aiohttp.ClientTimeout(total=HERMES_TIMEOUT)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                payload = {
                    "model": HERMES_MODEL,
                    "messages": [
                        {"role": "system",  "content": SYSTEM_PROMPT},
                        {"role": "user",    "content": query},
                    ],
                    "temperature":  0,
                    "max_tokens":   HERMES_MAX_TOKENS,
                    "stream":       False,
                }

                logger.info(f"[Hermes] Sending intent request for: '{query}'")
                async with session.post(
                    f"{HERMES_BASE}/chat/completions",
                    json=payload,
                ) as resp:

                    if resp.status != 200:
                        body = await resp.text()
                        logger.warning(
                            f"[Hermes] Non-200 response: {resp.status} — {body[:200]}"
                        )
                        return cls._fallback_intent(query)

                    data = await resp.json()
                    raw_response = (
                        data.get("choices", [{}])[0]
                            .get("message", {})
                            .get("content", "")
                    )
                    logger.info(f"[Hermes] Raw response: {raw_response[:400]}")

                    parsed = cls._extract_json(raw_response)
                    if parsed:
                        result = cls._normalize_intent(parsed, query)
                        _intent_cache[cache_key] = result
                        logger.info(f"[Hermes] Intent result: {result}")
                        return result
                    else:
                        logger.warning("[Hermes] Failed to parse JSON — using fallback")
                        return cls._fallback_intent(query)

        except asyncio.TimeoutError:
            logger.warning(f"[Hermes] Timeout after {HERMES_TIMEOUT}s — using fallback")
            return cls._fallback_intent(query)
        except aiohttp.ClientConnectorError:
            logger.warning("[Hermes] Connection refused — using fallback")
            return cls._fallback_intent(query)
        except Exception as exc:
            logger.error(f"[Hermes] Unexpected error: {exc}")
            return cls._fallback_intent(query)

    @classmethod
    def clear_cache(cls) -> int:
        """Clear the intent cache. Returns number of entries cleared."""
        count = len(_intent_cache)
        _intent_cache.clear()
        return count
