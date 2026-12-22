"""
Text-to-speech client for the Kokoro TTS Docker container.

Endpoint: POST {TTS_URL}/v1/audio/speech
Body: {"model": "kokoro", "input": text, "voice": TTS_VOICE, "response_format": "mp3"}
Response: raw MP3 bytes
"""

from __future__ import annotations

import logging
import os
import re
import aiohttp

logger = logging.getLogger(__name__)

TTS_URL = os.environ.get("TTS_URL", "http://localhost:8880")
TTS_VOICE = os.environ.get("TTS_VOICE", "am_santa")

# Module-level reference to the shared aiohttp session; set by main.py at startup.
_http_session: aiohttp.ClientSession | None = None


def set_session(session: aiohttp.ClientSession) -> None:
    global _http_session
    _http_session = session


def get_session() -> aiohttp.ClientSession:
    if _http_session is None:
        raise RuntimeError("aiohttp ClientSession has not been initialised. Call set_session() first.")
    return _http_session


_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"  # symbols & pictographs, emoticons, transport, supplemental
    "\U00002600-\U000027BF"  # misc symbols & dingbats
    "\U0001F1E6-\U0001F1FF"  # regional indicators (flags)
    "\U0000FE0F"             # variation selector-16
    "\U0000200D"             # zero-width joiner
    "]+",
    flags=re.UNICODE,
)


def _strip_markdown(text: str) -> str:
    """Strip markdown + emojis so Kokoro speaks clean prose."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'`{1,3}[^`]*`{1,3}', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = re.sub(r'^\s*[-*]\s+', '', text, flags=re.MULTILINE)
    text = _EMOJI_RE.sub('', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


async def list_voices(client_session: aiohttp.ClientSession | None = None) -> dict | None:
    """Fetch the Kokoro voice catalog. Returns the parsed JSON or None on error."""
    session = client_session or get_session()
    url = f"{TTS_URL}/v1/audio/voices"
    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with session.get(url, timeout=timeout) as resp:
            if resp.status != 200:
                logger.error("Kokoro /voices returned HTTP %d", resp.status)
                return None
            return await resp.json()
    except Exception:
        logger.exception("Error fetching voice catalog from %s", url)
        return None


async def synthesize(
    text: str,
    client_session: aiohttp.ClientSession | None = None,
    voice: str | None = None,
) -> bytes | None:
    """
    Synthesize speech from text using the Kokoro TTS service.

    Args:
        text: The text to speak.
        client_session: Optional aiohttp session override; defaults to the module-level session.
        voice: Optional Kokoro voice override (e.g. "af_bella"). Falls back to TTS_VOICE
            env default when None/empty.

    Returns:
        Raw MP3 bytes, or None on error.
    """
    session = client_session or get_session()
    url = f"{TTS_URL}/v1/audio/speech"
    clean_text = _strip_markdown(text)

    payload = {
        "model": "kokoro",
        "input": clean_text,
        "voice": (voice or "").strip() or TTS_VOICE,
        "response_format": "mp3",
    }

    try:
        timeout = aiohttp.ClientTimeout(total=30)
        async with session.post(url, json=payload, timeout=timeout) as resp:
            if resp.status != 200:
                logger.error("TTS returned HTTP %d", resp.status)
                return None
            mp3_bytes = await resp.read()
    except Exception:
        logger.exception("Error calling TTS service at %s", url)
        return None

    if not mp3_bytes:
        logger.error("TTS returned empty audio bytes")
        return None

    logger.debug("TTS synthesized %d bytes of MP3", len(mp3_bytes))
    return mp3_bytes


_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+')


# Kokoro returns nothing until a whole request is synthesised, so a long sentence
# is cut at clause boundaries. The first piece is short to get sound out early;
# later ones are longer, because they are made while earlier ones play and every
# cut costs a little natural intonation.
_CLAUSE_RE = re.compile(r'[,;:]\s+')
_FIRST_MIN, _FIRST_MAX = 25, 60
_NEXT_MIN, _NEXT_MAX = 60, 140


def take_chunk(buf: str, first: bool) -> tuple[str, str] | None:
    """Take the next speakable chunk off *buf*, as (chunk, rest).

    Returns None when more text is needed. Called on a growing buffer while the
    LLM streams, and on complete text.
    """
    lo, hi = (_FIRST_MIN, _FIRST_MAX) if first else (_NEXT_MIN, _NEXT_MAX)
    sentence = _SENTENCE_SPLIT_RE.search(buf)
    end = sentence.start() if sentence else len(buf)
    if end > hi:
        # Not worth cutting if only a word or two of the sentence would be left.
        limit = end - 15 if sentence else end
        for m in _CLAUSE_RE.finditer(buf, lo, end):
            if m.end() <= limit:
                return buf[:m.start() + 1].strip(), buf[m.end():]
    if sentence:
        return buf[:end].strip(), buf[sentence.end():]
    return None


def split_chunks(text: str) -> list[str]:
    """Split complete text into speakable chunks."""
    chunks: list[str] = []
    while (taken := take_chunk(text, first=not chunks)) is not None:
        chunk, text = taken
        if chunk:
            chunks.append(chunk)
    if text.strip():
        chunks.append(text.strip())
    return chunks


async def synthesize_sentences(
    text: str,
    client_session: aiohttp.ClientSession | None = None,
    voice: str | None = None,
):
    """Async generator that yields (text, MP3 bytes) for each chunk of *text*.

    Chunks are synthesised one at a time, so the first is available while later
    ones are still being made.
    """
    clean = _strip_markdown(text)
    for chunk in split_chunks(clean):
        mp3 = await synthesize(chunk, client_session=client_session, voice=voice)
        if mp3:
            yield chunk, mp3
