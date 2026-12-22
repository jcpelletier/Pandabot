# Changelog

## v270

- fix(gateway): the VRAM poller starts with the gateway instead of on the first terminal connection, and only once. After a restart with no terminal connected, nothing was managing the GPU; each reconnect also added another poller. Whisper is preloaded at startup too.

## v269

- ci: install the voice gateway's web packages (fastapi, uvicorn, python-multipart) so its tests can run.

## v268

- feat(gpu): voice and Steam now share the GPU automatically (`gpu_mode.py`). `launch_steam` moves Kokoro to the CPU so the game gets the card; `shutdown_steam` moves it back. The gateway's VRAM poller checks every minute, so Steam started over Moonlight or closed from its own menu is handled too. Replaces the poller's `docker stop`, which forgot it had stopped Kokoro when the gateway restarted and left voice silent for months.
- feat(gpu): a local LLM service (Gemma or Qwen) is stopped while its profile is not active; the bot already starts it on demand. An idle Qwen was holding 2.2 GB of VRAM.
- fix(steam): `shutdown_steam` ran `steam -shutdown` as the bot user instead of `genesis`, who owns the Steam session.
- feat(voice): long sentences are synthesised clause by clause, and a short "Let me check." is spoken when a lookup starts, so speech begins sooner.
- feat(voice): `/transcribe` accepts a `turn_id`, echoed on `speak_chunk` and `speak_done`. The gateway stops sending audio for a turn the user has interrupted. Chunks also carry their text.

## v267

- docs: the example config and README use the current DeepSeek model name, `deepseek-flash` (V4.1 Flash). DeepSeek retired V4 Flash and keeps `deepseek-v4-flash` only as an alias.

## v266

- feat(family): family wall board tools behind `ENABLE_FAMILY_BOARD`: `query_family_board`, `family_task_metrics`, `manage_family_chore`, `mark_family_chore` and `family_calendar`. They talk to the FamilyChores board server over HTTP (`FAMILY_BOARD_URL`), so the board keeps its database, audit trail and calendar credentials. Writes preview first and run on "yes" (passed as `extra_confirm_tools`). Requires FamilyChores' `/api/board/today` and `/api/board/instances`.

## v265

- chore: gitignore `webhook.secret`, the /notify shared secret that now sits in the clone on panda.

## v264

- ci: push deploys removed; panda-deployer on panda now pulls `main` every 10 minutes (or on demand) and health-checks with rollback. No Tailscale or SSH secrets in CI.

## v263

- security: deploy.yml hardcoded the real Tailscale IP and SSH username in three places; parameterize via `PANDA_HOST`/`PANDA_USER` repo secrets, matching pandabot-core's own `deploy.yml`. Also scrub a LAN IP and a real username out of older changelog entries now that the repo is public.

## v262

- feat(gateway): serve the terminal's APK update channel. The Flutter app has been checking `/apk/latest` on launch and installing the result itself since it shipped, but the server half was never deployed — the route did not exist, so every check 404'd and `voice_test.py publish` dropped 174 MB builds into `/opt/apk` where nothing could reach them. Getting a build onto the device therefore still needed adb and Developer options, which is exactly what the channel was meant to remove. Adds `apk.py` (directory convention, JSON sidecar parsing, sha256, newest-build-per-flavor selection) plus `/apk/latest` (metadata) and `/apk/download` (bytes), both Bearer-authed like the rest of the gateway, so the channel is only reachable on the LAN or over Tailscale.

## v261

- fix(bot): the pending-confirmation shortcut only ever tracked one queued destructive action per channel, so a preview turn that proposed several calls at once (e.g. four file moves) silently dropped all but the last one when the user said "yes" — matches a live bug where PandaBot created a directory on confirmation but never executed the file moves previewed alongside it. Now consumes the full batch from pandabot-core's updated `ConfirmationManager`/`on_confirm` contract in both the text-reply and button-confirm paths, and wraps the text shortcut in `keep_typing()` so a long-running move doesn't leave the channel silent. Requires the matching pandabot-core fix to be live first.

## v260

- docs(llm): documented `PANDABOT_PROFILE_DEEPSEEK_EFFORT` (`none`/`low`/`high`/`max`) and set it to `low` in the example. Pandabot is the latency-sensitive path — Discord chat and, worse, the voice gateway, where the user hears silence while the model thinks — and its work is mostly tool dispatch rather than deep reasoning, so DeepSeek's default `high` effort buys little and costs response time. Requires the pandabot-core `reasoning_effort` plumbing.
- docs: corrected the local llama.cpp section against the live server. The profiles are commented out in `.env.example` but are set and live in `/opt/discord-bot/.env`: `ENABLE_LOCAL_LLM=true`, `llama-server.service` running with Gemma 3 1B resident, `:8081` healthy, `active_model.txt` = `deepseek`. Names both systemd units (`llama-server`, `llama-server-qwen`) and the 4 GB VRAM reason they are mutually exclusive.

## v259

- feat(tools): add a `mkdir` action to `manage_files` so the bot can create a new show/season folder before moving episodes into it. `move` will not create missing destination parents, which dead-ended one-off manual sorting of compilation discs (e.g. Jake and the Never Land Pirates) into a not-yet-existing show or season directory. `mkdir` creates parents (`mkdir -p`), is idempotent, keeps the `confirmed=False` preview gate, and stays sandboxed to `MEDIA_PATH`/`STAGING_PATH`.

## v258

- fix(tools): `query_llm_usage` imported the deleted local `llm_usage.py` module (removed as dead code, superseded by `pandabot_core.llm.usage`) and crashed with `No module named 'llm_usage'` on every call. Now imports `pandabot_core.llm.usage` directly.

## v257

- chore: trunk-based development cutover (PandaEcosystem epic #9) — `main` is the only branch; merge = release, gated by the per-PR PandaQA validation. Deploy workflow is main-only, restarts `discord-bot` **and** `pandabot-voice` (the voice gateway moves off the retired staging clone), and health-checks both after deploy. `promote-to-prod.sh` removed.


## v256

- feat: wire the `message_bot` inter-bot tool (channel-as-inbox). Pandabot can now relay requests to its siblings — e.g. ask PandaBot-Dev to start a long-term goal or report goal progress, or ask PandaBot-Devops for infrastructure changes — by posting in the target bot's channel. Built from `BOT_CHANNELS`; one-way (the target acts and replies in its own channel). No new dependencies.

## v255

- chore(stt): gate the per-utterance debug WAV write behind `STT_DEBUG_SAVE_WAV` (off by default) and write to `STT_DEBUG_DIR`/system temp instead of a hardcoded `/opt/discord-bot/` path — it previously ran unconditionally on every transcription
- chore: gitignore `REVIEW.md` and the STT debug capture files

## v254

- feat(tools): switch project-management tools from OpenProject to GitHub Issues. Replaced the OpenProject tool group with GitHub issue tools (`list_github_issues`, `get_github_issue`, `list_github_sub_issues`, `search_github_issues`, `list_github_milestones`, `create_github_issue`, `update_github_issue`) backed by `pandabot_core.pm.github` and gated by `ENABLE_GITHUB_PM`. Requires `GITHUB_TOKEN` in `.env`. OpenProject (`OP_URL`/`OP_API_KEY`/`ENABLE_OPENPROJECT`) is removed.

## v253

- fix(scheduler): guard against double-firing slow recurring tasks. The 60 s poll loop fired due tasks asynchronously but only marked them `done` after their tool calls + LLM generation finished. A task slower than the poll interval — e.g. the weekly OpenProject report (8 SSH-backed API calls plus a generation) — was re-fetched while still `done=0` and fired again, and each duplicate fire scheduled its own next occurrence, so the task multiplied week over week (1→2→4 pending rows observed). The poller now tracks in-flight task ids and skips any already running.

## v252

- fix(scheduler): support `{results[N]}` indexing in `generative_prompt`. The weekly Jellyfin digest was rendering a template with literal `{total_items}`/`{new_additions_count}` placeholders because its prompt used `{results[0]}`/`{results[1]}` indexing, which the substitution code did not understand. Unsubstituted tokens reached the LLM and triggered fill-in-the-blank hallucination. `_render_results_template()` now resolves indexed forms first, then the literal `{results}` blob; out-of-range indices are left untouched so failures stay visible.

## v251

- feat(stt): VRAM poller now manages Kokoro Docker container alongside Whisper. On low VRAM (game launched), stops Kokoro container to reclaim its ~870 MiB; restarts it when VRAM recovers. Poller now starts even with STT_DEVICE=cpu as long as STT_KOKORO_CONTAINER is set.

## v250

- fix(voice): tighten brevity instruction — hard 3-sentence maximum with no exceptions, explicit prohibition on enumerating lists. Previous instruction had a loophole ("list everything" justified longer responses) that the model was exploiting.

## v249

- fix(voice): cap parallel TTS at 2 concurrent Kokoro calls via semaphore. Unlimited parallelism overloaded the TTS container and caused timeouts on longer responses. Semaphore(2) keeps sentence N+1 in flight while N broadcasts without hammering Kokoro.

## v248

- feat(voice): parallelize TTS sentence synthesis — sentence N+1's Kokoro call fires immediately while sentence N is being broadcast, cutting multi-sentence response time from sum(TTS) to max(TTS) + overhead. Part of OP#153 latency reduction.

## v247

- feat(voice): LLM response streaming → sentence-boundary TTS. Voice gateway now synthesizes and broadcasts each sentence as LLM tokens arrive instead of waiting for the full response. First audio fires within ~1s of the LLM starting to answer. Part of OP#153 latency reduction.

## v246

- feat(stt): GPU-resident Whisper (cuda float32) with proactive VRAM eviction/reload poller. Frees ~1.8 GB within 60s of a Steam game launching without needing a voice turn; reloads automatically once VRAM recovers. Part of OP#153 latency reduction.

## v245

- feat(bot): static system prompt for prompt caching; per-turn dynamic context (timestamp + variety seed) now rides on the user message instead. Adds an explicit "be varied / avoid default jokes" instruction in `pandabot_extras` paired with a `[Variety seed: <adj> <noun>]` hint per call to break the repetitive-joke pattern. Injection happens in `_run_claude_loop` so Discord text and voice STT paths both get it.
- docs: README and `.env.example` now show DeepSeek as the default LLM profile (matches production); Haiku moved to the commented "alternative" block. CLAUDE.md gains a "Caching strategy" section explaining why the system prompt must stay static.

## v244

- chore(ci): add PR test workflow (`.github/workflows/test.yml`) — runs pytest with pandabot-core checked out, matching the other ecosystem repos
- test: add `tests/test_merge_dir.py` covering the `manage_files` merge action

## v243

- fix(cast): use user-scoped Jellyfin endpoint for movie/series search — unscoped /Items returns 0 results for video types on this server

## v242

- fix(cast): correct Jellyfin subtitle VTT URL by inserting required mediaSourceId path segment (was returning 404 to Cast receiver)

## v241

- fix(cast): make video cast streams seekable so seeking no longer restarts the video — direct-play (`?static=true`) for Chromecast-compatible H264/AAC MP4, HLS `master.m3u8` for incompatible codecs; `cast_video` envelope now carries `content_type`

## v240

- feat(gateway): add POST /debug/inject endpoint for automated UI/Cast testing without TTS

## v239

- feat(video): include `runtime_ticks` in cast_video envelope so Flutter app always has the full video duration up front

## v238

- chore: rename local paths from PandaMigration to PandaEcosystem in CLAUDE.md

## v237

- chore: update local paths in CLAUDE.md for repo move from Downloads to GitHub directory

## v236

- feat(video): add `play_video` tool — searches Jellyfin for a movie or show and casts it to a Chromecast via the Flutter voice terminal; supports resume position and external subtitle tracks

## v235

- feat(jellyfin): add `create_playlist` — creates a new Jellyfin music playlist (Discord + Flutter)
- feat(jellyfin): add `add_currently_playing_to_playlist` — adds the active Jellyfin audio track to an existing playlist (Discord + Flutter)
- feat(jellyfin): add `play_playlist` — plays a named playlist via the Flutter voice terminal (Flutter-only)
- feat(jellyfin): playlist priority in `play_music` — when only a track name is given (no artist), checks playlists first before searching tracks

## v234

- fix(voice): don't store silent (tool-dispatched) turns in session history — prevents LLM from regurgitating play_radio/play_music response text on repeat requests instead of calling the tool again
- fix(voice): strengthen RADIO system prompt: "EVERY time, even if you called it moments ago" to prevent history-induced skipping

## v233

- feat(files): add `merge` action to `manage_files` — moves all files from source dir into an existing dest dir and removes the source; prevents hallucinated multi-move workflows for album consolidation
- fix(voice): add RADIO section to voice gateway system prompt so LLM reliably calls `play_radio`/`stop_radio`/`radio_status` instead of hallucinating a response

## v232

- fix(streaming): remove pychromecast from server; radio casting now uses cast_target in play_radio WS envelope (same pattern as play_music) — Flutter's flutter_chrome_cast SDK handles Chromecast; list_speakers reads from gateway GET /cast_devices

## v231

- add internet radio streaming tools: `play_radio`, `stop_radio`, `radio_status`, `list_speakers`; stations discovered via Radio Browser API by call sign; local playback pushes WS envelope to Flutter terminal; cast path uses pychromecast; voice gateway gets `/play_radio` and `/stop_radio` endpoints; gated behind `ENABLE_STREAMING=true`

## v230

- weather: switch to imperial units (°F, mph, inches); fix home location to Rockland, MA

## v229

- deploy: restart `pandabot-voice` alongside `discord-bot-staging` on staging deploys so voice gateway picks up new tools.py automatically

## v228

- add `get_weather` tool: current conditions + 7-day forecast via Open-Meteo (no API key required); default location from `HOME_LATITUDE`/`HOME_LONGITUDE` env vars; named city lookup via Open-Meteo Geocoding API; gated behind `ENABLE_WEATHER=true`

## v227

- voice gateway Discord mirror: log success at INFO level so mirrored Android Auto turns are visible in the pandabot-voice journal without needing a root log-level change.

## v226

- Android Auto gateway (WP-139): extracted post-STT logic from `/transcribe` into `_process_utterance()` and added a new `POST /chat` endpoint that accepts `{"text", "device_id", "voice"}` and runs the full Claude→TTS pipeline without Whisper. Used by the Android Auto background service — Google Assistant provides transcription via App Action intents; the service posts the extracted text directly to `/chat` instead of sending raw audio.

## v225

- Natural cadence pauses (Story #133): Flutter `_drainChunkQueue` now inserts a 150-350 ms pause every 2-3 sentence chunks for responses of 3+ chunks total, giving longer answers a more conversational delivery. The pause interval (`_pauseEvery`: 2 or 3) is randomised per turn in `_onStreamingComplete`; the duration is random within the 150-350 ms range each time. Short 1- or 2-sentence answers play straight through. Barge-in remains instant because the `_bargedIn` flag is checked immediately after each `Future.delayed`. All changes in `pandabot-flutter/lib/main.dart`; no gateway changes.
- `notify-discord.sh` cleanup: removed empty `"device_id": ""` field from the JSON payload (no functional change).

## v224

- Voice STT GPU (Story #132): `stt.py` now supports GPU-accelerated Whisper via three new env vars: `STT_DEVICE` (cuda/cpu, default cpu), `STT_COMPUTE_TYPE` (float16/int8, default int8), `STT_GPU_MIN_FREE_MB` (default 1000). When `STT_DEVICE=cuda`, a per-transcription nvidia-smi check queries free VRAM; if less than `STT_GPU_MIN_FREE_MB` is available (gaming is active and consuming most of the GTX 970's 4 GB), the call automatically falls back to a lazy-loaded CPU model for that turn without disrupting the game. The GPU model is reused on the next turn once the game releases memory. Primary model load errors (driver mismatch, no CUDA) automatically fall back to CPU int8 and log the failure. Added all three vars to `.env.example`.

## v223

- Voice latency (Story #131 — WP-131): three round-trip improvements:
  1. **Sentence streaming**: `/transcribe` now synthesises each sentence individually and broadcasts it as `{type: speak_chunk, seq, audio_b64}` over the WebSocket before returning HTTP 202. `speak_done` is sent after the last chunk. The Flutter client queues and plays chunks as they arrive; first audio now starts while later sentences are still synthesising. Full MP3 return path (HTTP 200) retained for backwards compatibility.
  2. **STT beam_size**: `STT_BEAM_SIZE` env var (default 1) replaces the hardcoded `beam_size=5` in `stt.py`. Greedy decode is ~2× faster at minimal accuracy cost. Set `STT_BEAM_SIZE=5` in `.env` to restore the previous behaviour. Added to `.env.example`.
  3. **Silent prefix removed**: `tts.py` no longer prepends a 300 ms silent MP3 to every TTS response. The prefix was added to stabilise ExoPlayer against a bitrate-transition idle event; that root cause was fixed in the Flutter app (audio session stays in play+record mode). Removing it saves ~300 ms per turn.

## v222

- Set `TTS_VOICE` default to `am_santa` (was `af_heart`) in `tts.py` and `.env.example`; updated server `.env` directly so any new deploy or unset env var falls back to `am_santa` without needing per-call overrides.

## v221

- Voice notifications (Story #130): scheduled-task `/speak` calls now pass `voice: am_santa` so the ambient terminal speaks notifications in the same voice as live TTS. Added `voice` field to `SpeakPayload` in the voice gateway; `_speak_via_gateway` in `bot.py` includes the voice in its POST body.
- Voice scheduling fix: added SCHEDULING rule to `_VOICE_PREAMBLE` that overrides the "answer immediately" instruction for future-time requests, so "tell me a joke in two minutes" via voice now correctly calls `manage_schedule` instead of answering inline.

## v220

- Jenkins failure alert (Story #109): `notify-discord.sh` now also POSTs a push notification to the voice gateway (`/push`) on FAILURE so the Flutter ambient terminal shows an alert banner. Token read from `/opt/discord-bot/voice-gateway.token`.

## v219

- Cast (Story #125): add `JELLYFIN_CAST_BASE_URL` env var; `_cast_stream_url` now uses it so Cast streams go via the HTTPS reverse proxy (`https://jellyfin.jpelletier.com`) rather than the bare LAN address. Newer Cast firmware blocks HTTP media. Falls back to `JELLYFIN_PUBLIC_URL` when not set.

## v218

- Cast (Story #125): fix silent Cast playback — add `_cast_stream_url()` using `.mp3` extension to force Jellyfin transcoding; include `cast_url` in `_track_to_queue_item` so Flutter uses the MP3 URL for Cast (accurate `audio/mpeg` content-type) while local ExoPlayer keeps the lossless `static=true` URL.

## v217

- Cast (Story #125): `play_music` now accepts `cast_target` parameter; all four emit paths include it in the `play_audio` envelope when set.
- Voice gateway: incoming WebSocket `cast_devices` messages are now parsed and stored per device; Chromecast device names are injected into the per-request LLM system prompt for Cast routing.

## v216

- Music: fix album track fetch — add `Recursive=true` and `SortOrder=Ascending` to `_jf_album_tracks()` so tracks in disc subfolders are returned correctly.

## v215

- Voice notifications: non-LLM alerts (Jenkins failures, disk/watchdog monitors, scheduled reminders, media pipeline) now also speak through the Flutter voice app when a client is connected. Voice gateway gains `POST /speak` — TTS-synthesises text and broadcasts base64 MP3 as a `{type: 'speak'}` WebSocket event. `post_notification_to()` fire-and-forgets to `/speak` after every Discord send. Discord markdown and status emoji are stripped before TTS.

## v214

- Voice gateway: per-request TTS voice selection (WP #121). `/transcribe` now accepts a `voice` form field or `X-Tts-Voice` header; falls back to `TTS_VOICE` env when absent. New `GET /voices` proxies Kokoro's voice catalog and `POST /tts-preview { voice, text }` returns a short audition MP3 (capped at 200 chars). Backwards compatible — old clients keep using the env default.

## v213

- Voice gateway: music control intent shortcuts. Pattern-match common phrases (pause, resume, next, previous, loop, exit music, etc.) against the STT transcript before invoking the LLM — dispatch the tool directly. Three rounds of preamble strengthening did not fully stop the LLM hallucinating acknowledgements without calling the tool; this guarantees the tool fires for the most common utterances.

## v212

- Voice gateway preamble v3: dramatically stricter rules for music control tools. Hallucinated acknowledgements ("Going back to the previous track" without calling previous_track, etc.) were captured in live tests. New preamble lists each common phrasing with the REQUIRED tool name and explicitly forbids "tool-less prose" responses.

## v211

- Voice gateway music tools: add previous_track, exit_music, set_loop_mode. exit_music is a hard stop (clears the now-playing card); stop_music remains soft (queue saved for 'resume music')
- Voice preamble: explicit vocabulary mapping for all music control commands including loop/repeat, previous/back, and the soft/hard stop distinction

## v210

- Voice preamble: tighter rule for music control commands — LLM must NEVER second-guess playback state ("no music is playing", "nothing to skip"). The client is source of truth; just call the tool. Adds next/previous/continue to the always-call-the-tool list.

## v209

- Voice gateway preamble: add explicit "MUST call play_music / pause / skip / etc. — do not just acknowledge" rule, after the LLM was caught replying "Playing the Moulin Rouge soundtrack" with stop_reason=end_turn and no tool call

## v208

- Voice gateway music: stream/art URLs now use JELLYFIN_PUBLIC_URL (falls back to JELLYFIN_URL) so the Android client can reach Jellyfin on the LAN — the internal http://localhost:8096 is correct for the gateway but unreachable from the phone
- play_music success no longer suppresses TTS; the gateway speaks the summary ("Shuffling 14 tracks by Bob Marley...") and the client kicks off the music queue once TTS finishes. Music control tools (pause/resume/skip/stop) stay silent.

## v207

- Voice gateway music tools (OpenProject #112, #113): play_music searches the Jellyfin library and assembles a play queue (track/album/artist), with album-wins-tiebreak and a not-found echo that the LLM speaks back verbatim
- Add pause_music, resume_music, skip_track, stop_music tools
- New WebSocket envelopes play_audio (queue + metadata) and playback_control (pause/resume/skip/stop) broadcast to the connected device
- TTS suppression: music-control tools set a per-request voice_ctx flag; /transcribe returns 204 No Content in that case so the client does not try to play a response. Discord mirror still receives the turn.
- Stream URLs use ?api_key= query-string auth so just_audio can consume them with no custom HTTP source

## v206

- Voice gateway TTS: prepend 300ms of silent MP3 to every response so Android AudioTrack warmup does not clip the first ~250ms ("Bob is 10" -> "ob is 10")

## v205

- Voice gateway preamble: forbid switch_model calls (voice runs on whatever model the operator chose in Discord), and require tool use for factual questions to prevent hallucinated answers when running on weaker local models

## v204

- Merge sync: reconcile staging with main's promotion bookkeeping commits so promote-to-prod can fast-forward

## v203

- Voice gateway: stricter voice preamble (no emojis, no category-label-colon structure, prefer one short sentence, summarise lists in prose)
- Voice gateway TTS: strip emojis before synthesis so they aren't read aloud as descriptive words

## v202

- Voice gateway: prepend voice-mode system prompt (1-3 sentence limit, no markdown, no follow-up questions)

## v201

- Voice gateway TTS: add 30s timeout; strip markdown before synthesis so Kokoro doesn't read symbols aloud

## v200

- Voice gateway: warm Whisper model in background on WebSocket client connect
- Voice gateway: broadcast conversation turn events over WebSocket for client history display
- Voice gateway: switch default STT model from medium to small for faster transcription
- Voice gateway: wire up Discord mirror (DISCORD_BOT_TOKEN now set in .env)

## v199

- Voice gateway STT: switch from Docker HTTP API to local faster_whisper library (reuses pre-downloaded medium model at /opt/discord-bot/models; Docker API was timing out on model download)

## v198

- Voice gateway: reject audio < 1000 bytes before calling Whisper (prevents hang on empty recordings)

## v197
- Add voice_gateway/ FastAPI service: voice terminal bridge (Whisper STT → Claude loop → Kokoro TTS)
- WebSocket /ws streams state events (thinking/speaking/idle) to Flutter app
- Discord mirror posts all voice conversation turns to configured channel
- Add pandabot-voice.service systemd unit for deployment to panda

## v196
- Add trigger_dev_agent tool (gated by ENABLE_DEV_AGENT=true) to hand off dev tasks to Pandabot-Dev
- POSTs to Pandabot-Dev webhook at DEV_AGENT_URL (default http://localhost:8766/dev-task)
- Claude uses this when a user requests a code change to any Pandabot repo

## v195
- Post changelog entry on startup (was previously missing despite CHANGELOG.md existing)

## v194
- Show Confirm/Cancel buttons after destructive-action previews instead of requiring the user to type "yes"; clicking Confirm executes the action, Cancel dismisses it; text "yes" still works as a fallback

## v193
- Fix !qwen (and !gemma) failing inside systemd service: replace sudo+sudoers with polkit rule so discord-bot can start/stop llama-server units directly via systemctl; fixes "unable to change to root gid" error
- Fix double model switch banners: production bot was on v187 (predates channel guard) — double posts stop once production is promoted

## v192
- Guarantee model switch banner = model running: await ensure_model before sending banner for local profiles (!gemma, !qwen); if load fails, send error instead of banner

## v191
- Fix !qwen silently doing nothing: add PANDABOT_PROFILE_QWEN_* to server .env so qwen appears in get_available_profiles(); document in .env.example alongside all other named profiles

## v190
- Fix duplicate !command responses: bots no longer process commands in channels other than their own DISCORD_CHANNEL_ID
- Add fallback !<profile> handler so any available profile (e.g. !qwen) works even without a dedicated cog command

## v189
- Trigger local model swap immediately after !qwen/!gemma instead of waiting for the next query

## v188
- Gemma and qwen local models now share port 8081 — only one loads at a time; switching calls switch-model.sh to stop the current service and start the requested one before the next query

## v187
- Send model_switch_banner directly to Discord when the LLM calls switch_model via plain language, matching the visual confirmation shown by !commands

## v186
- Add !commands (alias !help) that lists all registered !commands with descriptions and aliases

## v185
- Move model switch commands (!deepseek/!haiku/!gemma/!model) to pandabot-core as a discord.ext.commands.Cog registered in main()

## v184
- Add !deepseek, !haiku, !gemma commands that switch LLM profiles without going through the LLM loop; add !model for status; route all !-prefixed messages in the main channel directly to process_commands so switches work reliably regardless of active model

## v183
- Add workflow_dispatch trigger to deploy workflow so promote_to_production can explicitly trigger Actions after branch advance

## v182
- Pre-fetch family info for person names detected in incoming messages and inject as context before calling the LLM; fixes family queries with local models (gemma) that are unreliable at function calling

## v181
- docs: update deploy instructions — GitHub Actions auto-deploys on push to staging/main; remove stale manual SSH deploy steps from CLAUDE.md

## v180
- Force query_family_info tool call for questions about specific people: tool description now marks itself as authoritative source (no guessing from training data); system prompt adds CRITICAL rule requiring the tool before answering any personal detail question

## v179
- Add query_model_status tool: returns active profile name, model, and all available profiles

## v178
- Fix switch_model tool description to dynamically list actual configured profiles instead of hardcoded 'gemma/deepseek/haiku', so Claude knows 'qwen' is valid when that profile is configured

## v177
- Add partial Name matching fallback in `_query_family_info` (e.g. "Diane" matches "Diane Pelletier") before falling through to full fuzzy search
- Improve name-based lookup UX: no longer shows "No exact match" when a partial Name match is found

## v176
- Rewrite _query_family_info logic based on actual sheet schema (each row is a person, "Relationship to Joel" column, centered on Joel)
- When person="Joel" + relationship: searches "Relationship to Joel" column for matching value
- When person is someone else + relationship: also filters by person mention
- When just person: finds exact Name match, falls back to fuzzy search
- Update tool description to match actual sheet column names

## v175
- Fix family lookup query logic: search by person name, then optionally filter results by relationship column (was backwards — was searching column named after relationship for the person's name)
- Remove duplicate comment line in imports block

## v174
- Fix staging crash on boot: add missing `SheetReader`/`Cache` imports and quoted forward-ref type annotations to prevent `NameError` at import time

## v172
- Add family lookup feature (query_family_info tool) — Google Sheets-backed family relationship queries with TTL cache

## v171
- Switch local LLM to Qwen2.5-1.5B-Instruct (Q4_K_M) — faster, smaller VRAM footprint
- Increase llama-server ctx-size 16384 → 32768 (KV on CPU, no VRAM cost) to fit tool definitions

## v170
- Switch local LLM from Gemma 4 E2B to Qwen2.5-3B-Instruct (Q4_K_M)
- Rename local LLM profile from "gemma" to "qwen" in bot.py default and staging .env

## v169
- Fix llama_manager.py port default: 11434 (Ollama) → 8081 (llama-server CUDA build)
- Update module docstring to reflect llama-server backend

## v168
- Switch local LLM backend from llama-server (Vulkan) to Ollama (CUDA)
- llama_manager.py simplified to health check only — Ollama manages GPU automatically
- Model served at localhost:11434 as gemma-local

## v167
- Gemma always runs in gpu-full mode; removed idle-to-CPU fallback (CPU inference unusably slow)
- Bot ensures gpu-full at startup instead of lazily on first query

## v166
- Kokoro idle manager: auto-switches TTS to GPU when users join voice, back to CPU on idle/leave
- Speaks "Voice ready." in voice channel after GPU warmup completes
- Controlled by ENABLE_KOKORO_IDLE env var (default false)

## v165
- Startup announcement now shows active model (e.g. "— powered by haiku")

## v164
- Add local LLM support: Gemma via llama.cpp with GPU idle management
- switch_model tool: say "switch to gemma/deepseek/haiku" to change models at runtime
- llama_manager.py: auto-switches llama-server to GPU on Gemma requests, returns to CPU after idle timeout
- Multi-profile provider system in pandabot-core: PANDABOT_PROFILE_* env vars, active profile persisted to active_model.txt

## v163
- Add AGENTS.md for Jules AI coding agent guidance

## v162
- Add GitHub Actions deploy workflow: push to staging branch auto-deploys to discord-bot-staging, push to main auto-deploys to production; requires TAILSCALE_AUTHKEY and PANDA_SSH_KEY secrets

## v161
- Switch branch convention: staging branch deploys to discord-bot-staging, main is production-only (promoted via promote-to-prod.sh)
- Rewrite promote-to-prod.sh: merges staging → main via --ff-only, pushes main, deploys to /opt/discord-bot
- Update CLAUDE.md to document new branch workflow

## v160
- Strengthen CLAUDE.md staging-first rule: explicitly state main is the staging branch, never deploy directly to production, and include QA step in the deploy workflow

## v159
- Add promote-to-prod.sh script for promoting staging commit to production
- Update CLAUDE.md deploy docs to document two-stage push → staging → promote workflow

## v158
- Fix process_proposals dedup: use repr(optype).encode() instead of bytes(optype) — optype is a Rust enum; bytes() raises TypeError, crashing every process_proposals call and leaving DAVE session stuck in pending state

## v157
- Fix DAVE decryption: deduplicate process_proposals() and process_commit() on DaveSession in addition to process_welcome() — dual WS connections both call process_commit() on the same session; the second call fails, triggering _recover_from_invalid_commit → reinit_dave_session which resets the entire DAVE session and discards all established cryptors (NoValidCryptorFound manager_count=1); skipping duplicate payloads within 1s prevents the recovery loop

## v156
- Fix DAVE decryption root cause: deduplicate process_welcome() calls on DaveSession — two concurrent WebSocket connections both receive and process the same MLS welcome payload, with the second call corrupting the group state; now skipped when same payload arrives within 1s on the same session instance

## v155
- Fix DAVE decryption: debounce reinit_dave_session at the VoiceConnectionState class level with a 1s window; two concurrent WebSocket connections were calling reinit within the same millisecond, sending two MLS key packages, causing the second welcome to overwrite the first and leave the remote user with no sender cryptor (NoValidCryptorFound manager_count=1)

## v154
- Add TTS_TRIGGER_BOT_IDS env var: comma-separated bot user IDs that are allowed to trigger auto-join/leave, same as human users (enables PandaBot-QA voice tests to drive Pandabot into the channel)

## v153
- DAVE diagnostics: log get_user_ids() on decrypt failure; monkey-patch reinit_dave_session to count/log each call; add 30s periodic session monitor after voice join to track when user_ids is populated

## v151
- Temporary: expose MLS/DAVE debug log via filtered handler to diagnose key exchange failure (remove after diagnosis)

## v150
- Stop TTS-speaking bot replies to text messages — voice replies are for STT-triggered responses only
- Fix SSRC race: when voice_recv passes user=None (SSRC not yet mapped), fall back to _ssrc_to_id lookup so first-burst audio isn't silently dropped
- Upgrade DAVE decrypt failure log from debug to warning so failures are visible

## v149
- Re-add DAVE decryption with corrected logic: drop packets when session not ready (instead of passing ciphertext to Opus decoder), handle can_passthrough for CNG/silence, drop on decrypt failure

## v148
- Remove manual DAVE decryption code and all DAVE investigation diagnostics (packet file dumps, per-packet PCM stats, first-packet hex logs, CRC32 tracking, packet manifests); voice control now relies on DAVE being disabled in Discord server settings instead

## v147
- Wait for MLS key exchange before attempting DAVE decrypt; drop packets silently until user key is in group

## v146
- Strip DAVE E2E layer before Opus decode — was the root cause of garbage audio reaching Whisper

## v145
- Enable guild_members privileged intent to fix voice SSRC→user mapping delay and auto-leave logic

## v144
- Remove dead code: scheduler.py, llm_usage.py, llm_provider.py, tests/test_scheduler.py (all superseded by pandabot_core equivalents since v141)

## v143
- Migrate test fixtures to pandabot_core.testing: conftest.py now uses stub_discord() and tmp_db via pandabot_core; test_fire_task.py mock_claude fixture uses FakeProvider from core instead of local _MockProvider

## v142
- Add CLAUDE.md documenting architecture, pandabot-core dependency, and dead code

## v141
- Migrate bot.py and tools.py to pandabot_core shared infrastructure: scheduler, llm loop, discord_comms, identity, telemetry, llm usage/provider now all sourced from pandabot_core package instead of local copies

## v140
- Add parent_wp_id to update_op_work_package: pass a work package ID to reparent, or -1 to clear the parent entirely

## v139
- Fix send_with_retry: also retry on aiohttp.ClientConnectorError and OSError (network blips), not just Discord 5xx — previously a momentary connection failure silently dropped the reply

## v138
- Add update_op_work_package tool: update subject, type, description, assignee, status, dates on existing work packages via PATCH with lockVersion

## v137
- Add OpenProject tools: set_op_project_parent (hierarchy via PATCH), create_op_work_package, list_op_types; create_op_project now accepts optional parent arg

## v136
- Switch OpenProject auth from OPENPROJECT_USER/OPENPROJECT_PASSWORD to OPENPROJECT_API_KEY; use Basic Auth with "apikey" username per OpenProject API v3 spec

## v135
- Fix notify-discord.sh execute bit: was tracked as 100644 in git so every pull landed it as non-executable, causing Jenkins post-build steps to fail with Permission denied

## v134
- Add SCHEDULED_TASK_PING_USER_ID env var: when set, @pings that user on all terminal scheduled task results (condition met, gave up, success, error) but not on intermediate condition-check pending messages

## v133
- Fix typing indicator: use channel._state.http.send_typing() directly instead of channel.typing() which leaks background tasks and causes 429 rate limits

## v132
- Fix typing indicator crash: catch all exceptions in _keep_typing() loop so Discord errors don't silently kill the indicator
- Add OPERATOR_SSH_CMD env var: when set, system prompt includes WSL SSH connection context so bot tailors command examples to the operator's machine

## v131
- Fix silent empty replies: add fallback message when LLM returns blank response, and skip empty chunks before sending

## v130
- Add send_with_retry() helper: all channel.send calls now retry up to 3 times with exponential backoff (1s, 2s, 4s) on transient Discord 5xx errors

## v129
- Fix get_performance_history timing out when PCP/pmcd is unavailable: reduce timeout from 30s to 10s and add sar (sysstat) fallback for CPU queries that includes average idle %

## v128
- Add OpenProject integration behind ENABLE_OPENPROJECT flag: list/get projects, list/search/get work packages, list versions and version tickets, list project members, create projects, add/remove project members

## v127
- Fix condition_check tasks with generative_prompt firing the LLM immediately on first check regardless of whether the condition was met (caused premature "disc finished ripping" notifications)

## v126
- Add TRUSTED_BOT_IDS env var: comma-separated bot user IDs whose messages bypass the bot filter in on_message, allowing PandaQA to send test prompts to #pandabot and receive replies

## v125
- Restrict Pandabot to its configured channel only — was accidentally responding in all channels including #pandabot-qa

## v124
- Fix scheduled tasks being wiped on every deploy — `scheduler.db` (and `llm_usage.db`) are now in `.gitignore` and untracked from git. Previously `git pull` overwrote the live database with the empty placeholder committed in v109.

## v123
- Fix "no such table: scheduled_tasks" error when asking the bot about scheduled tasks on a fresh DB — `manage_schedule` now calls `init_db()` before querying, so the table always exists.

## v122
- Fix misleading "Error talking to Claude" messages — changed to "Error processing request" so the error text doesn't falsely blame the LLM provider (Claude/DeepSeek/etc.)
- Add parameter validation in `execute_tool()` — missing required parameters now produce a clear error message instead of a raw `KeyError` that appears as "Error talking to Claude: 'action'"
- Increase tool-call limit from 10 to 25 — smaller/faster models (DeepSeek Flash) tend to make more sequential tool calls and were hitting the limit mid-query

## v120
- Fix 400 errors on tool-call queries: DeepSeek reasoning models return `reasoning_content` that must be echoed back each turn; the OpenAI-compat provider now captures and replays it. Same passthrough added for Anthropic thinking blocks.
- Inject live LLM provider and model name into the system prompt so the bot accurately answers "what model are you running on?" instead of hallucinating.

## v119
- Increase channel history context from 10 to 15 messages.

## v118
- Respond to all messages in a channel without requiring an @mention. Mention text is still stripped if present.

## v117
- Fix DeepSeek model name: `OPENAI_COMPAT_PRIMARY_MODEL` corrected to `deepseek-v4-flash` (was `deepseek-chat`).
- Fix DeepSeek pricing in `llm_usage`: `deepseek-v4-flash` $0.14/$0.28 per M tokens, `deepseek-v4-pro` $0.435/$0.87 per M tokens (cache-miss rates from platform.deepseek.com).

## v116
- Add `llm_provider.py`: pluggable LLM backend abstraction supporting Anthropic and any OpenAI-compatible API (DeepSeek, Groq, Ollama, etc.). Providers expose `format_tool_definitions`, `complete`, and `complete_simple`; the agentic loop and scheduler use `get_provider()` throughout.
- Switch active backend to DeepSeek V4 Flash (`deepseek-v4-flash`) via `LLM_PROVIDER=openai_compat`. No upgrade model set; DeepSeek handles all operations including `manage_schedule`.
- Retain model-upgrade path for `manage_schedule`: when `OPENAI_COMPAT_UPGRADE_MODEL` is set, the primary model's tool-call choice triggers a re-issue to the upgrade model. Currently unused (upgrade_model empty).
- Add `provider` column to `llm_usage` table (additive migration, existing rows default to `anthropic`). `query_llm_usage(by_model)` now shows provider alongside model for cross-provider cost comparison.
- Add DeepSeek pricing to `llm_usage`: `deepseek-v4-flash` at $0.14/M input, $0.28/M output; `deepseek-v4-pro` at $0.435/M input, $0.87/M output.
- Message history is now stored as canonical plain dicts (Anthropic format); the OpenAI-compat provider translates on the way out, enforcing strict role ordering and content-gap rules.
- Add `openai>=1.0.0` to `requirements.txt`.

## v115
- Fix movie hallucination bug: `query_media_library(find_files)` now defaults to `file_type="video"`, filtering results to known video extensions (`.mkv`, `.mp4`, `.avi`, etc.) and tagging each result as `[VIDEO]` or `[OTHER]`. The tool schema exposes the new `file_type` parameter (`"video"` | `"all"`). The system prompt now includes a cross-verification rule: `query_jellyfin(search_movies)` is the authority on what movies exist — filesystem matches must be verified via `file_info` before reporting as movies.
- New tests: `TestQueryMediaLibraryFileType` (8 tests) and `TestQueryMediaLibrarySchema` (3 tests) covering video filtering, all-files mode, header labels, and schema validation.

## v114
- Add `!hear` command: plays back the last captured `stt_raw_pcm.wav` (raw 48kHz stereo) and `stt_debug_latest.wav` (16kHz Whisper input) through the voice channel so the user can hear exactly what the bot recorded. This is the key diagnostic to determine whether the STT failure is in audio reception (noise) or in Whisper configuration (degraded but intelligible speech).
- Improve Whisper: add `initial_prompt="Voice chat transcription."` to steer away from YouTube-style hallucinations ("Thanks for watching!" etc.) that appear when audio looks noise-like to the model.
- Improve Whisper logging: log per-segment `no_speech_prob` and `avg_logprob` so we can see at runtime why segments are accepted or discarded; log a clear diagnostic hint when no segments are returned.
- Improve hallucination message: tell the user to run `!hear` to play back what the bot captured.

## v113
- No code changes — pre-commit hook requires v113 entry for the auto-bump from v112.

## v112
- Audio content quality fix: reset Opus decoder at utterance start to clear Comfort Noise Generator (CNG) prediction state accumulated from SILK NB frames between utterances (4.3% of packets). Previously, CNG parameters in the decoder's inter-frame prediction memory (adaptive codebook, LPC coefficients, pitch synthesis filter) destroyed the pitch harmonic structure of the next utterance's CELT NB frames, causing PitchAuto to drop from ~0.54 to ~0.12-0.18. Now the decoder is recreated on each speech→silence→speech transition, giving a clean prediction slate.
- CRC32 checksum tracking: compute `zlib.crc32` of every Opus payload and store per-utterance in `_utt_crcs` dict. CRC32 lists are saved to the utterance manifest (`packet_crc32_first5`, `packet_crc32_count`) for unambiguous correlation between saved `.bin` packet files and debug WAV recordings.
- Fix `test_decoder_state.py` bugs: Methods C/D/E crash from ctypes `LP_c_short` list-slice bug in re-encode loop (use `ctypes.Array` slice instead of Python list slice for `opus_encode` input). Pre-initialize `metrics_c`/`metrics_d`/`pcm_c`/`pcm_d` to avoid `NameError` in summary when all packets fail to decode.

## v111
- Fix typo in `test_decoder_state.py`: `_load_libus()` → `_load_libopus()` (NameError on line 57).

## v110
- Add `test_decoder_state.py` — offline decoder state comparison script: decodes saved Opus packets 4 ways (persistent discord.opus.Decoder, per-packet fresh decoder, persistent ctypes libopus, per-packet ctypes libopus), compares PCM metrics (RMS, peak, flat runs, pitch), and re-encodes decoded PCM back to Opus (Method E) to compare TOC bytes against original packets.

## v109
- Fix TTS silent skip for STT-triggered responses: `speak_response()` now logs when the voice client is not connected (previously returned silently with zero diagnostic trail), and the second mid-stream disconnect check also logs. `_on_stt_transcript()` now pings `_voice_last_play[guild_id]` at the start of the pipeline (before Whisper transcription) to prevent `task_voice_idle_check` from disconnecting the bot during the ~8-11s Whisper+Claude processing window. Prior to this fix, if the last TTS play was more than `TTS_IDLE_TIMEOUT` (300s) ago, the idle checker would disconnect the bot between audio capture and TTS response — the hallucination diagnostic message would reach Claude, Claude would reply, but `speak_response()` would silently return because `_voice_clients.get(guild_id)` was `None`.

## v107
- SSRC mapping audit: extract Synchronization Source (SSRC) from RTP header bytes 8-11 for every incoming audio packet. The `STTSink` now maintains an `_ssrc_map` dict tracking which SSRC belongs to which Discord user. Per-packet logs include `ssrc=N`, first-packet log shows SSRC+seq+ts, and `info.txt` saves the SSRC per packet. On each utterance, an SSRC audit log line reports the user's SSRC and the full mapping table — critical for verifying that the bot is actually receiving audio from the correct sender (SSRC mismatch = subscribed to wrong stream).
- Whisper hallucination handling: instead of returning `None` (which silenced the bot entirely), the hallucination detector now returns a diagnostic message: `"[Audio reception issue: the user said something but the bot's voice receiver only captured noise/silence. This is a known debug issue — audio packets are received but contain no recognizable speech.]"`. This ensures the bot speaks an audible response each time (confirming audio OUTPUT still works) and provides debug context to the LLM.

## v106
- (Placeholder — next version)

## v105
- Loopback audio reception test (`!test_audio`): bot generates a 1-second 440Hz sine wave, plays it into the voice channel while simultaneously listening in loopback mode. The `STTSink` gains `loopback_mode` (bypasses bot-user filter) and `suppress_transcribe` (prevents Whisper transcription of the test tone). New analysis script `analyze_loopback.py` compares original vs captured signal (cross-correlation, dominant frequency, SNR, RMS).
- `_start_listening()` now accepts `**sink_kwargs` forwarded to `STTSink` constructor for per-call configuration.

## v104
- Diagnose decrypted_data vs data.opus: save BOTH `packet.decrypted_data` and `data.opus` as separate `.bin` files for each packet (_decrypted.bin and _raw_opus.bin suffixes). Info.txt now includes comparison showing whether the two sources are identical or different — critical for determining if `decrypted_data` exposes the actual decrypted Opus payload or the pre-decryption ciphertext.

## v103
- Instrumentation: simultaneous packet+WAV capture — STTSink now tracks which saved `.bin` Opus packets contribute to each utterance via `_utt_packets` dict. On silence/flush, saves `stt_utterance_packets.json` manifest mapping packet filenames to the PCM WAV. Enables offline correlation: decode the same packets 4 ways (discord.opus.Decoder fresh, direct libopus 48k stereo, direct libopus 16k mono, bot pipeline) and compare pitch autocorrelation/spectral metrics to determine root cause of robotic audio.
- New analysis script: `analyze_correlated_capture.py` — server-side tool that reads the manifest, loads the live WAV, decodes packets 4 ways, computes pitch/spectral/RMS/ZCR/LR-corr metrics, transcribes all with Whisper medium, and prints a comparison table answering 4 key questions about decode-path integrity.

## v102
- Fix STT hallucination: remove tanh soft-clip from `_normalize_audio()` — testing with large-v3 showed that pure linear normalization changed transcription from "Thanks for watching!" (hallucination, no_speech=0.696) to "Thank you." (no_speech=0.759), and at RMS=0.3 gave no_speech=0.676. The tanh soft-clip was distorting the audio in a way that pushed Whisper toward its hallucination mode.
- Fix STT normalization: increase RMS target from 0.12 to 0.25 — bring quiet Opus-decoded speech further into Whisper's effective input range. Combined with linear-only normalization, higher RMS gives Whisper more signal to work with.
- Fix STT threshold: revert `no_speech_threshold` from 0.1 back to 0.6 (Whisper default) — the aggressive 0.1 setting was discarding valid speech segments. The original rationale (CELT NB narrowband audio scores low on speech detection) was correct, but the aggressive threshold was making things worse, not better.

## v101
- Fix v100 regression: the 15-tap triangular FIR low-pass filter (-3dB at ~3200Hz) destroyed the 2000-4000Hz frequency band (35%→9.2%), removing the consonant/sibilant information that Whisper needs for phoneme discrimination on CELT NB Opus audio. Replaced with simple decimation `mono[::3]` — since CELT NB has negligible energy above 8kHz (0.2% in 4-8kHz range), no anti-aliasing filter is needed. This replicates the same algorithm as `audioop.ratecv` but avoids the Python 3.12 C implementation bugs.

## v100
- Fix STT Whisper hallucination on clean audio: replace `audioop.ratecv` (linear interpolation without anti-aliasing) with numpy FIR low-pass filter + 3:1 decimation. `audioop.ratecv` on Python 3.12+ produces spike artifacts and stair-step distortion, causing all speech to be misclassified as noise/whisper by the Whisper model. The new numpy-based pipeline applies a 15-tap triangular anti-alias filter (~7kHz cutoff) before decimation, producing clean 16kHz output that Whisper can transcribe correctly.
- Replace `audioop.tomono` with numpy `mean()` channel mixing for consistency (both now use numpy instead of mixing audioop and numpy).

## v99
- Fix STT spectral distortion: remove pre-emphasis filter (α=0.97) — it was added in v97 to compensate for gain-induced spectral distortion, but with gain removed in v98 it now actively destroys the already-limited fundamental frequency (0-500Hz) content of CELT NB audio and further amplifies the 2-4kHz region, causing Whisper to see 83% of energy in 2-4kHz (vs ~20% for natural speech). Without pre-emphasis the raw spectral distribution is already unusual due to CELT NB narrowband encoding; adding pre-emphasis made it worse.
- Fix STT Whisper thresholds for CELT NB: raise `compression_ratio_threshold` 2.0→2.4 (CELT NB spectrally narrow audio can look "over-compressed" to Whisper's internal metrics); lower `no_speech_threshold` 0.3→0.1 (CELT NB audio scores low on Whisper's speech probability detector due to missing high-frequency content above 4kHz)

## v98
- Fix STT audio distortion: remove all hardware Opus decoder gain (set_gain calls) — set_gain() takes dB not amplitude multiplier (set_gain(8) = 2.51x not 8x), and packets with natural RMS=31485 (96% of max) were being hard-clipped even at low gain values. Software RMS normalization already targets the correct Whisper input level — hardware gain only added irreversible clipping distortion.

## v97
- Fix STT audio clipping: reduce Opus decoder gain 8→4; gain=8 was clipping on loud frames (peak=32768, 400 clipped samples/chunk) adding harmonic distortion that degrades Whisper recognition
- Fix STT spectral imbalance: add pre-emphasis filter (α=0.97) after 16kHz resampling; Discord audio arrives with ~12% sub-100Hz energy and only ~1% sibilance — pre-emphasis boosts above 300Hz to match Whisper's training distribution
- Fix STT hallucination filter: switch from exact-match to substring-match so variants like "I'll see you next time" are caught; expand list with common Whisper hallucination phrases

## v96
- Fix STT audio volume: call `decoder.set_gain(8)` on every Opus decoder (initial and replacement) — the default gain=1 produces PCM RMS ~2400, far below Whisper's effective range; gain=8 raises it to ~4700 without clipping
- Fix STT normalization: replace peak-based normalization with RMS-based normalization (`target_rms=0.12`) using soft-clip (tanh) — preserves speech-to-noise ratio better than peak norm when audio has occasional loud transients
- Fix STT Whisper thresholds: lower `no_speech_threshold` 0.6→0.3 and `log_prob_threshold` -1.0→-2.0 to accept quieter speech segments that the previous thresholds discarded as silence

## v95
- Fix STT speech detection: replace static RMS threshold with adaptive noise-floor tracking — dynamically adjusts based on observed background noise, preventing quiet speech from being gated out
- Fix STT audio levels: add `_normalize_audio()` to normalize peak amplitude to 0.80 before passing to Whisper — ensures consistent volume regardless of mic distance or speaking volume
- Fix STT transcription determinism: set `temperature=0.0` (greedy decoding) to reduce hallucinations and produce more consistent results
- Fix STT utterance loss on disconnect: add `flush()` method to `STTSink` — transcribes any buffered audio when the bot leaves the voice channel instead of discarding it
- Fix STT debugging: log per-utterance stats (duration, frame count, peak RMS, average RMS, noise floor) for diagnosing detection issues
- Fix STT minimum utterance length: raise `MIN_SECS` from 0.4 to 0.6 to avoid transcribing short clicks/pops
- **FIX STT ROOT CAUSE**: Remove `audioop.ratecv` 48kHz→16kHz resampling — its linear interpolation creates stair-step artifacts that confuse Whisper's VAD model, causing it to discard all audio as noise. Pass native 48kHz audio directly and let Whisper's internal band-limited resampler handle downsampling.
- **FIX STT ROOT CAUSE**: Disable Whisper VAD filter (`vad_filter=False`) — the VAD model was removing 100% of audio segments because the resampling artifacts made speech sound like noise to the VAD classifier. Whisper's built-in `no_speech_threshold` and `log_prob_threshold` provide sufficient silence rejection without VAD.
- **DIAGNOSTIC**: Add per-packet debug logging to `STTSink.write()` — logs packet type (RTP/Silence/Fake), sequence number, timestamp, Opus byte size, and decoded PCM stats (RMS, min, max, zero count, max flat run) for every packet in the first 50, then every 100th packet thereafter. Helps diagnose clicking-sound issue by revealing which packets produce garbled audio.
- **DIAGNOSTIC**: Save raw decoded PCM as WAV (`/opt/discord-bot/stt_raw_pcm.wav`) on silence detection and flush — captures the exact stereo 48kHz PCM output of `discord.opus.Decoder.decode()` so we can hear what the Opus decoder actually produces before any resampling or Whisper processing.
- **FIX OPUS DECODER CRASH**: Stop destroying the Opus decoder on "corrupted stream" errors — ~60% of Opus packets from Discord's jitter buffer are corrupt (opus_len=255, duplicate timestamps). Previously, `self._decoders.pop(uid, None)` destroyed the decoder state on every error, preventing Opus's internal error concealment from recovering. Now we skip bad packets and let the decoder recover naturally.

## v94
- Fix `query_system(aspect='hardware')` — replace `sudo dmidecode` (requires root, unavailable to `discord-bot` user) with world-readable sysfs DMI files for motherboard info and `/proc/meminfo` for RAM capacity

## v93
- Fix `query_system(aspect='hardware')` — replace `sudo dmidecode` (requires root, unavailable to `discord-bot` user) with world-readable sysfs DMI files for motherboard info and `/proc/meminfo` for RAM capacity

## v91
- Fix STT aliasing: replace naive [::3] decimation with audioop.ratecv (stdlib linear-interp resampler) for 48kHz→16kHz — eliminates aliasing that made speech unintelligible to Whisper

## v90
- Fix STT transcription: replace WAV temp-file path (av/ffmpeg conversion produced empty segments) with direct numpy float32 mono 16kHz array passed to model.transcribe()
- PCM conversion: 16-bit LE stereo 48kHz → float32 → mono (L+R average) → 16kHz (decimate ×3)
- Add numpy>=1.24.0 to requirements.txt

## v89
- Fix STT silence timer: replace asyncio future cancellation with threading.Timer (reliable cancel from voice_recv thread)
- Fix Whisper model download: set download_root=/opt/discord-bot/models; create /home/discord-bot so hf_xet can write its cache
- Remove CUDA attempt for Whisper (bot venv lacks CUDA runtime); use CPU int8 directly
- Clean up STTSink: remove fallback opus extraction path, simplify write()

## v88
- Fix STT: replace fedirz/faster-whisper-server (Gradio UI, no REST API) with in-process faster-whisper
- WhisperModel loads lazily on first speech; uses CUDA float16 with CPU int8 fallback
- Transcription runs in a thread executor; temp WAV written/deleted per utterance

## v87
- Fix STT crash: return wants_opus=True to bypass voice_recv decoder (crashed on first bad packet)
- Decode Opus→PCM ourselves per-user with per-packet error handling; bad packets silently skipped

## v86
- Fix discord-ext-voice-recv version pin (package uses alpha versioning, latest is 0.5.2a179)

## v85
- Fix STT: use discord-ext-voice-recv instead of discord.sinks (not in discord.py stdlib)
- STTSink now subclasses voice_recv.AudioSink with correct write(user, data) signature
- Connect with VoiceRecvClient when ENABLE_STT=true
- RMS gate prevents silent frames from ever reaching Whisper or Claude

## v84
- Add STT voice input via faster-whisper-server (Docker, GPU, medium model)
- Custom STTSink buffers per-user PCM, fires transcription after 1.5s silence
- Voice transcripts fed to Claude; reply posted to text channel and spoken via TTS
- Fix libopus not loading automatically — now explicitly loaded at startup
- ENABLE_STT, STT_URL, STT_MODEL, STT_SILENCE_TIMEOUT_SECS, STT_RMS_THRESHOLD env vars

## v83
- Add local TTS voice pipeline via Kokoro-82M (Docker, GPU, OpenAI-compatible endpoint)
- Add `!join` / `!leave` voice channel commands
- Add `TTS_AUTO_JOIN_CHANNEL_ID` — bot auto-joins watched channel on user entry, leaves when empty
- Sentence splitting with markdown stripping; concurrent TTS fetch overlaps with playback
- 5-minute idle auto-disconnect

## v82
- Add `restart_container` tool: restart any whitelisted Docker container with the standard confirmed-first flow
- Update `DOCKER_LOG_CONTAINERS` default to include `excalidraw` and `excalidraw-room`

## v81
- Add LLM usage logging — every Claude API call is recorded (model, tokens, estimated cost, user message) in SQLite
- New `query_llm_usage` tool: ask the bot "how much did we spend last month?" or "how much did that last question cost?" — supports `recent`, `daily`, `monthly`, and `by_model` breakdowns
- Token counts and per-call cost now appear in bot logs at INFO level

## v80
- Fix Claude API 400 error when channel history contains embed-only messages with no text content

## v79
- Add `query_crawl_analytics` tool — opt-in (`ENABLE_CRAWL_ANALYTICS=true`) HTTP analytics endpoint with `summary` and `export` actions; token stored in `.env` via `CRAWL_ANALYTICS_TOKEN`

## v78
- Fix `launch_steam` sudoers mismatch — remove `setsid` from sudo call so the rule matches, add PATH to env

## v77
- Fix `launch_steam` running as wrong user — now runs as the server user via sudoers so Steam can access its own home directory

## v76
- Add `launch_steam` — launch Steam in Big Picture mode on the server's local display

## v75
- Add `query_steam` — list installed games with sizes and last-played dates, or show disk usage sorted by size
- Add `manage_steam` — remove a Steam game with confirmation (deletes folder + ACF manifest)

## v74
- Enforce changelog entry in pre-commit hook — commits are blocked until `## v{N}` exists in CHANGELOG.md

## v73
- Fix missing changelog in startup announcement (v71/v72 entries were never written)

## v72
- Consolidate 17 tools → 13 for cleaner Haiku routing: `query_system` replaces `query_system_health` + `query_storage` + `query_network`; `query_jenkins` replaces three separate Jenkins read tools

## v71
- Add CHANGELOG.md — startup announcement now includes latest changes
- Git tag created automatically on every commit (pushed with `git push`)

## v70
- Add CHANGELOG.md — startup announcement now includes latest changes
- Git tag created automatically on every commit (pushed with `git push`)

## v69
- Add `shutdown_steam` tool — shut down Steam on demand after gaming sessions

## v68
- Add `search_movies` to `query_jellyfin` — genre/mood recommendations now use Jellyfin metadata (genres, ratings, plot summaries) instead of filesystem filenames
