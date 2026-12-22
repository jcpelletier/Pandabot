"""Voice turn streaming: chunking, the lookup filler, and interrupted turns."""

import asyncio
import base64

import pytest

from voice_gateway import main, tts


def test_short_sentences_are_not_cut():
    assert tts.split_chunks("Yeah, sure. It is done.") == ["Yeah, sure.", "It is done."]


def test_long_sentence_is_cut_at_clauses_without_losing_words():
    text = ("The original Star Wars trilogy is in your library, along with the prequels, "
            "the sequels, Rogue One, and a couple of the animated shows, so there is plenty "
            "to choose from if you want a long weekend of it.")
    chunks = tts.split_chunks(text)
    assert len(chunks) > 1
    assert len(chunks[0]) <= 60
    assert " ".join(chunks) == text


def test_numbers_are_not_cut():
    text = "There are about 1,234,567 files in the media folder on the big drive right now."
    assert tts.split_chunks(text) == [text]


def test_streamed_text_matches_the_original():
    text = "Well, that depends. " + "One thing, another thing, and a third thing altogether, " * 4 + "done."
    buf, chunks = "", []
    for ch in text:
        buf += ch
        while (taken := tts.take_chunk(buf, first=not chunks)) is not None:
            chunks.append(taken[0])
            buf = taken[1]
    assert " ".join(chunks + [buf.strip()]) == text


@pytest.fixture
def turn(monkeypatch):
    """Run one turn with a scripted LLM; returns (events, status_code)."""
    events = []

    async def broadcast(event, device_id):
        events.append(event)

    async def synthesize(text, session=None, voice=None):
        return text.encode()

    async def no_mirror(*a, **k):
        pass

    monkeypatch.setattr(main, "_broadcast", broadcast)
    monkeypatch.setattr(main.tts, "synthesize", synthesize)
    monkeypatch.setattr(main.discord_mirror, "post_turn", no_mirror)
    monkeypatch.setattr(main, "_latest_turn", {"d": "t1"})
    monkeypatch.setattr(main, "execute_tool", lambda name, params: "ok")

    def run(llm, turn_id="t1"):
        def loop(text, history, tools, execute, prompt, on_text_delta):
            return llm(execute, on_text_delta)
        monkeypatch.setattr(main, "run_claude_loop", loop)
        resp = asyncio.run(main._process_utterance("what movies", "d", None, None, turn_id=turn_id))
        return events, resp.status_code
    return run


def spoken(events):
    return [e["text"] for e in events if e.get("type") == "speak_chunk"]


def test_lookup_speaks_one_filler_then_the_answer(turn):
    def llm(execute, say):
        execute("query_jellyfin", {})
        execute("query_media_library", {})
        say("You have three.")
        return "You have three."
    events, status = turn(llm)
    texts = spoken(events)
    assert status == 202
    assert texts[0] in main._LOOKUP_FILLERS
    assert texts[1:] == ["You have three."]
    done = [e for e in events if e.get("type") == "speak_done"]
    assert done == [{"type": "speak_done", "total": 2, "turn_id": "t1", "device_id": "d"}]
    assert base64.b64decode(events[-2]["audio_b64"] if "audio_b64" in events[-2] else
                            [e for e in events if "audio_b64" in e][-1]["audio_b64"]) == b"You have three."


def test_no_filler_when_the_model_already_spoke_or_is_acting(turn):
    def llm(execute, say):
        execute("play_radio", {})
        say("Checking now. ")
        execute("query_jellyfin", {})
        say("Done.")
        return "Checking now. Done."
    events, _ = turn(llm)
    assert spoken(events) == ["Checking now.", "Done."]


def test_silent_turn_that_spoke_still_finishes(turn, monkeypatch):
    ctx = {}
    monkeypatch.setattr(main, "set_voice_context", lambda c: ctx.update(c=c) if c else None)

    def llm(execute, say):
        execute("query_jellyfin", {})
        ctx["c"]["silent_tts"] = True
        return "Playing."
    events, status = turn(llm)
    assert status == 202
    assert len(spoken(events)) == 1
    assert events[-1]["type"] == "speak_done"


def test_interrupted_turn_sends_no_more_audio(turn):
    def llm(execute, say):
        main._latest_turn["d"] = "t2"
        say("You will not hear this.")
        return "You will not hear this."
    events, _ = turn(llm)
    assert spoken(events) == []


def test_client_without_turn_ids_still_gets_audio(turn):
    def llm(execute, say):
        say("Hello.")
        return "Hello."
    events, _ = turn(llm, turn_id=None)
    assert spoken(events) == ["Hello."]
