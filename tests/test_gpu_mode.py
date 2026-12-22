"""GPU sharing between voice and Steam: which mode is chosen, and when."""

import time

import pytest

import gpu_mode
import tools


@pytest.fixture
def gpu(monkeypatch, tmp_path):
    """gpu_mode with Docker, Steam and llama-server replaced by plain state."""
    state = {"mode": "gpu", "steam": False, "switches": [], "fail": set()}

    def set_kokoro(mode):
        state["switches"].append(mode)
        if mode in state["fail"]:
            return False
        state["mode"] = mode
        return True

    monkeypatch.setattr(gpu_mode, "HOLD_FILE", str(tmp_path / "hold"))
    monkeypatch.setattr(gpu_mode, "LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.setattr(gpu_mode, "_cooldown_until", 0.0)
    monkeypatch.setattr(gpu_mode, "kokoro_mode", lambda: state["mode"])
    monkeypatch.setattr(gpu_mode, "steam_running", lambda: state["steam"])
    monkeypatch.setattr(gpu_mode, "_set_kokoro", set_kokoro)
    monkeypatch.setattr(gpu_mode, "_stop_idle_local_models", lambda: False)
    monkeypatch.setattr(gpu_mode, "_apply_in_background", gpu_mode.apply)
    return state


def poll(free_mb):
    gpu_mode.reconcile(free_mb, 1000, 3000)


def test_steam_started_elsewhere_moves_voice_to_cpu(gpu):
    gpu["steam"] = True
    poll(1500)
    assert gpu["mode"] == "cpu"


def test_steam_closed_from_its_own_menu_moves_voice_back(gpu):
    gpu.update(mode="cpu", steam=False)
    poll(3900)
    assert gpu["mode"] == "gpu"


def test_voice_stays_on_cpu_while_steam_runs_even_with_free_vram(gpu):
    gpu.update(mode="cpu", steam=True)
    poll(3900)
    assert gpu["switches"] == []


def test_poll_during_launch_does_not_take_the_gpu_back(gpu):
    """Steam needs time to appear as a process after launch_steam."""
    gpu_mode.request_game_mode()
    assert gpu["mode"] == "cpu"
    poll(3900)
    assert gpu["mode"] == "cpu"


def test_abandoned_launch_expires(gpu, monkeypatch):
    gpu_mode.request_game_mode()
    later = time.time() + gpu_mode.LAUNCH_HOLD_SECS + 1
    monkeypatch.setattr(gpu_mode.time, "time", lambda: later)
    poll(3900)
    assert gpu["mode"] == "gpu"


def test_voice_request_loses_to_running_steam(gpu):
    gpu.update(mode="cpu", steam=True)
    gpu_mode.request_voice_mode()
    assert gpu["mode"] == "cpu"


def test_low_vram_without_steam_yields_then_waits(gpu):
    poll(500)
    assert gpu["mode"] == "cpu"
    poll(3900)
    assert gpu["mode"] == "cpu", "must not bounce straight back"


def test_stopped_kokoro_is_always_brought_back(gpu):
    """It once stayed stopped for months because only memory knew why."""
    gpu["mode"] = "stopped"
    poll(3900)
    assert gpu["mode"] == "gpu"
    gpu["mode"] = "stopped"
    poll(1500)
    assert gpu["mode"] == "cpu"


def test_gpu_failure_falls_back_to_cpu(gpu):
    gpu.update(mode="cpu", fail={"gpu"})
    poll(3900)
    assert gpu["mode"] == "cpu"
    assert gpu["switches"] == ["gpu", "cpu"]
    poll(3900)
    assert gpu["switches"] == ["gpu", "cpu"], "must not retry every minute"


def test_healthy_state_is_left_alone(gpu):
    poll(1500)
    assert gpu["switches"] == []


@pytest.mark.parametrize("env,running,expected", [
    ('["DEVICE=cpu"]', "true", "cpu"),
    ('["PATH=/bin"]', "true", "gpu"),
    ('["PATH=/bin"]', "false", "stopped"),
])
def test_kokoro_mode_reads_docker(monkeypatch, env, running, expected):
    class R:
        returncode = 0
        stdout = '{"running":%s,"env":%s}' % (running, env)
    monkeypatch.setattr(gpu_mode.subprocess, "run", lambda *a, **k: R())
    assert gpu_mode.kokoro_mode() == expected


@pytest.fixture
def units(monkeypatch, tmp_path):
    """systemctl replaced by a set of running units."""
    monkeypatch.setattr(gpu_mode, "ACTIVE_MODEL_FILE", str(tmp_path / "active_model.txt"))
    monkeypatch.delenv("PANDABOT_DEFAULT_PROFILE", raising=False)
    running = {"llama-server-qwen"}

    def run(cmd, **k):
        class R:
            returncode = 0
            stderr = ""
        if cmd[1] == "is-active":
            R.returncode = 0 if cmd[-1] in running else 3
        elif cmd[1] == "stop":
            running.discard(cmd[-1])
        return R()
    monkeypatch.setattr(gpu_mode.subprocess, "run", run)
    return running


def set_profile(name):
    with open(gpu_mode.ACTIVE_MODEL_FILE, "w") as fh:
        fh.write(name)


def test_idle_local_model_is_stopped(units):
    set_profile("deepseek")
    assert gpu_mode._stop_idle_local_models() is True
    assert units == set()
    assert gpu_mode._stop_idle_local_models() is False


def test_local_model_is_kept_when_the_profile_is_unknown(units):
    assert gpu_mode._stop_idle_local_models() is False


def test_local_model_in_use_is_kept(units):
    set_profile("deepseek")
    set_profile("qwen")  # switched in Discord, another process
    assert gpu_mode._stop_idle_local_models() is False
    assert units == {"llama-server-qwen"}


def test_low_vram_caused_by_an_idle_model_keeps_voice_on_the_gpu(gpu, monkeypatch):
    """After a reboot Qwen and Kokoro both start on the GPU."""
    monkeypatch.setattr(gpu_mode, "_stop_idle_local_models", lambda: True)
    poll(600)
    assert gpu["mode"] == "gpu"


# --- the Steam tools --------------------------------------------------------

def test_launch_frees_the_gpu_first(monkeypatch):
    order = []

    class NotRunning:
        returncode = 1
    monkeypatch.setattr(tools.subprocess, "run", lambda *a, **k: NotRunning())
    monkeypatch.setattr(tools.subprocess, "Popen", lambda cmd, **k: order.append(cmd[-1]))
    monkeypatch.setattr(gpu_mode, "request_game_mode", lambda: order.append("game"))
    tools.launch_steam()
    assert order == ["game", "-gamepadui"]


def test_shutdown_runs_as_genesis_and_returns_the_gpu(monkeypatch):
    calls, running = [], iter([True, False, False])
    monkeypatch.setattr(gpu_mode, "steam_running", lambda: next(running))
    monkeypatch.setattr(tools.subprocess, "run", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(gpu_mode, "request_voice_mode", lambda: calls.append("voice"))
    assert "cleanly" in tools.shutdown_steam()
    assert calls == [["sudo", "-u", "genesis", "-H", "/usr/games/steam", "-shutdown"], "voice"]


def test_failed_shutdown_keeps_the_gpu_for_steam(monkeypatch):
    calls = []
    monkeypatch.setattr(gpu_mode, "steam_running", lambda: True)
    monkeypatch.setattr(tools, "_stop_steam", lambda: "Could not stop Steam")
    monkeypatch.setattr(gpu_mode, "request_voice_mode", lambda: calls.append("voice"))
    tools.shutdown_steam()
    assert calls == []
