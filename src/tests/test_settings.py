import pytest

from video_assistant.settings import Settings, find_effectcraft_cli
from video_assistant.security import normalize_local_origin, parse_allowed_origins


def test_allowed_ui_origins_accept_only_loopback_and_normalize():
    assert parse_allowed_origins(
        " http://localhost:5173, http://127.0.0.1:5173 "
    ) == ("http://localhost:5173", "http://127.0.0.1:5173")
    assert normalize_local_origin("http://[::1]:80/") == "http://[::1]"


def test_allowed_ui_origins_reject_public_hosts_and_paths():
    with pytest.raises(ValueError, match="localhost"):
        parse_allowed_origins("https://public.example")
    with pytest.raises(ValueError, match="localhost"):
        parse_allowed_origins("http://localhost:5173/app")
    with pytest.raises(ValueError, match="localhost"):
        parse_allowed_origins("http://@localhost:5173")


def test_effectcraft_cli_is_found_in_documented_local_install_path(
    tmp_path, monkeypatch
):
    install = tmp_path / "Programs" / "ArtCraft" / "EffectCraft"
    install.mkdir(parents=True)
    executable = install / "effectcraft-cli.exe"
    executable.write_bytes(b"test executable")

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("EFFECTCRAFT_CLI", "")
    monkeypatch.setattr("video_assistant.settings.shutil.which", lambda _name: None)

    assert find_effectcraft_cli() == str(executable)
    assert Settings.from_env().effectcraft_cli == str(executable)


def test_effectcraft_cli_environment_override_takes_precedence(monkeypatch):
    configured = r"C:\custom\effectcraft-cli.exe"
    monkeypatch.setenv("EFFECTCRAFT_CLI", configured)
    assert find_effectcraft_cli() == configured
