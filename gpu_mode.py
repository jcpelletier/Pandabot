"""
Share panda's one GPU (4 GB) between the voice stack and games.

Two modes:

  voice : Kokoro TTS on the GPU. The normal state; replies are about 5x faster.
  game  : Kokoro on the CPU, so Steam gets the whole card. Voice still works,
          just slower.

A local LLM (Gemma or Qwen) takes 1 to 2 GB, which leaves no room for Kokoro.
Whichever is running is stopped unless it is the active profile; the bot starts
it again on demand (llama_manager.ensure_model). With !gemma or !qwen active the
model keeps the GPU and Kokoro uses the CPU.

Who switches:

  launch_steam / shutdown_steam (tools.py) switch straight away, via
  request_game_mode() and request_voice_mode().

  reconcile(), called every minute by the voice gateway's VRAM poller, catches
  everything else: Steam started over Moonlight, or closed from its own menu.

launch_steam and the poller run in different processes, so the real mode is
always read from Docker, switches are serialised with a file lock, and "Steam is
about to start" is a small hold file rather than a variable.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
import urllib.request
from contextlib import contextmanager

import llama_manager

try:
    import fcntl
except ImportError:  # Windows dev box: tests only, single process
    fcntl = None

log = logging.getLogger("panda-bot.gpu-mode")

_HERE = os.path.dirname(os.path.abspath(__file__))

CONTAINER = os.environ.get("STT_KOKORO_CONTAINER", "kokoro")
KOKORO_URL = os.environ.get("TTS_URL", "http://localhost:8880")
COMPOSE_FILES = {
    "gpu": os.environ.get("KOKORO_COMPOSE_GPU", "/opt/kokoro/docker-compose.yml"),
    "cpu": os.environ.get("KOKORO_COMPOSE_CPU", "/opt/kokoro/docker-compose-cpu.yml"),
}
LLAMA_UNITS = ("llama-server", "llama-server-qwen")

# Written by the Discord bot on every !<profile> switch. Read directly because
# pandabot_core caches the profile per process, so the gateway would miss a switch.
ACTIVE_MODEL_FILE = os.path.join(os.environ.get("PANDABOT_DATA_DIR") or _HERE, "active_model.txt")

HOLD_FILE = os.path.join(_HERE, "gpu_mode.hold")
LOCK_FILE = os.path.join(_HERE, "gpu_mode.lock")

# Steam takes a while to appear as a process. Until then the poller must not
# mistake "Steam not running" for "the game is over".
LAUNCH_HOLD_SECS = 180
# After giving the GPU up to something other than Steam, wait before retaking it
# so the two cannot trade it back and forth every minute.
RETRY_COOLDOWN_SECS = 600

_cooldown_until = 0.0


# --- state ------------------------------------------------------------------

def steam_running() -> bool:
    return subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode == 0


def kokoro_mode() -> str | None:
    """'gpu', 'cpu', 'stopped', or None if the container can't be inspected."""
    try:
        r = subprocess.run(
            ["docker", "inspect", CONTAINER, "--format",
             '{"running":{{.State.Running}},"env":{{json .Config.Env}}}'],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            return None
        info = json.loads(r.stdout)
    except Exception:
        log.warning("could not inspect the %s container", CONTAINER)
        return None
    if not info["running"]:
        return "stopped"
    return "cpu" if "DEVICE=cpu" in (info["env"] or []) else "gpu"


def _hold_active() -> bool:
    try:
        with open(HOLD_FILE) as fh:
            return time.time() < float(fh.read().strip())
    except (OSError, ValueError):
        return False


def _set_hold(seconds: float) -> None:
    try:
        with open(HOLD_FILE, "w") as fh:
            fh.write(str(time.time() + seconds))
    except OSError:
        log.exception("could not write %s", HOLD_FILE)


@contextmanager
def _lock():
    if fcntl is None:
        yield
        return
    with open(LOCK_FILE, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


# --- switching --------------------------------------------------------------

def _local_model_active() -> bool:
    try:
        with open(ACTIVE_MODEL_FILE) as fh:
            profile = fh.read().strip()
    except OSError:
        profile = ""
    profile = profile or os.environ.get("PANDABOT_DEFAULT_PROFILE", "")
    # Unknown: leave the local model alone.
    return not profile or llama_manager.is_local_profile(profile)


def _stop_idle_local_models() -> bool:
    """Stop a local LLM nobody is using. True if one was stopped."""
    if _local_model_active():
        return False
    stopped = False
    for unit in LLAMA_UNITS:
        try:
            if subprocess.run(["systemctl", "is-active", "--quiet", unit],
                              capture_output=True).returncode != 0:
                continue
            log.info("stopping %s: its profile is not active", unit)
            r = subprocess.run(["systemctl", "stop", unit],
                               capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                stopped = True
            else:
                log.warning("could not stop %s: %s", unit, r.stderr.strip())
        except Exception:
            log.exception("could not stop %s", unit)
    return stopped


def _warm_kokoro() -> bool:
    """Wait for Kokoro, then make it speak once so the first real reply is fast."""
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{KOKORO_URL}/health", timeout=2).close()
            break
        except Exception:
            time.sleep(1)
    else:
        return False
    try:
        body = json.dumps({"model": "kokoro", "input": "Ready.",
                           "voice": os.environ.get("TTS_VOICE", "am_santa"),
                           "response_format": "mp3"}).encode()
        req = urllib.request.Request(f"{KOKORO_URL}/v1/audio/speech", body,
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return len(resp.read()) > 0
    except Exception:
        log.exception("Kokoro is up but could not speak")
        return False


def _set_kokoro(mode: str) -> bool:
    if kokoro_mode() == mode:
        return True
    log.info("switching Kokoro to the %s", mode.upper())
    try:
        r = subprocess.run(
            ["docker", "compose", "-f", COMPOSE_FILES[mode], "up", "-d"],
            capture_output=True, text=True, timeout=90,
        )
    except Exception:
        log.exception("Kokoro switch to %s failed", mode)
        return False
    if r.returncode != 0:
        log.error("Kokoro switch to %s failed: %s", mode, r.stderr.strip())
        return False
    ok = _warm_kokoro()
    log.info("Kokoro on the %s: %s", mode.upper(), "ready" if ok else "NOT ready")
    return ok


def apply(mode: str) -> bool:
    """Switch to 'gpu' (voice) or 'cpu' (game). Falls back to the CPU on failure."""
    with _lock():
        # A queued voice switch can be overtaken by a launch: check again now.
        if mode == "gpu" and (steam_running() or _hold_active()):
            log.info("Steam is starting or running; leaving Kokoro on the CPU")
            return False
        _stop_idle_local_models()
        ok = _set_kokoro(mode)
        if not ok and mode == "gpu":
            log.error("Kokoro failed on the GPU; going back to the CPU")
            _start_cooldown()
            _set_kokoro("cpu")
        return ok


def _start_cooldown() -> None:
    global _cooldown_until
    _cooldown_until = time.time() + RETRY_COOLDOWN_SECS


def _apply_in_background(mode: str) -> None:
    threading.Thread(target=apply, args=(mode,), name=f"gpu-mode-{mode}", daemon=True).start()


def request_game_mode() -> None:
    """Steam is about to start: free the GPU without delaying the launch."""
    if not CONTAINER:
        return
    _set_hold(LAUNCH_HOLD_SECS)
    _apply_in_background("cpu")


def request_voice_mode() -> None:
    """Steam has closed: give the GPU back to voice."""
    if not CONTAINER:
        return
    _set_hold(0)
    _apply_in_background("gpu")


def reconcile(free_mb: int, min_free_mb: int, reload_free_mb: int) -> None:
    """Put Kokoro where it belongs, given what is running and the free VRAM."""
    if not CONTAINER:
        return
    mode = kokoro_mode()
    if mode is None:
        return
    if steam_running() or _hold_active():
        if mode != "cpu":
            apply("cpu")
        else:
            _stop_idle_local_models()
    elif _stop_idle_local_models():
        return  # free_mb is out of date now; decide on the next poll
    elif mode == "gpu":
        if free_mb < min_free_mb:
            log.info("only %d MB of VRAM free without Steam; Kokoro yields the GPU", free_mb)
            _start_cooldown()
            apply("cpu")
    elif free_mb >= reload_free_mb and time.time() >= _cooldown_until:
        apply("gpu")
    elif mode == "stopped":
        apply("cpu")
