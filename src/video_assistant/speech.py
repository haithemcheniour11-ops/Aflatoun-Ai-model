from __future__ import annotations

import wave
from contextlib import contextmanager
from pathlib import Path


class SpeechError(RuntimeError):
    """A local Windows speech-synthesis failure."""


@contextmanager
def _com_initialized():
    try:
        import pywintypes
        import pythoncom
    except ImportError as exc:
        raise SpeechError("Windows COM support is unavailable; install pywin32.") from exc
    try:
        pythoncom.CoInitialize()
    except pywintypes.com_error as exc:
        raise SpeechError("Windows COM could not initialize local speech.") from exc
    try:
        yield pythoncom
    finally:
        try:
            pythoncom.CoUninitialize()
        except pywintypes.com_error as exc:
            raise SpeechError("Windows COM could not close local speech.") from exc


def installed_voices() -> list[str]:
    try:
        import pywintypes
        import win32com.client
    except ImportError as exc:
        raise SpeechError(
            "Windows SAPI speech synthesis is unavailable; install the Windows "
            "pywin32 dependency and an offline system voice."
        ) from exc
    try:
        with _com_initialized():
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voices = voice.GetVoices()
            return [
                voices.Item(index).GetDescription()
                for index in range(voices.Count)
            ]
    except (OSError, AttributeError, pywintypes.com_error) as exc:
        raise SpeechError("Windows SAPI could not enumerate installed voices.") from exc


def _create_voice():
    try:
        import pywintypes
        import win32com.client

    except ImportError as exc:
        raise SpeechError(
            "Local Windows speech synthesis is unavailable; install pywin32."
        ) from exc
    try:
        return win32com.client.Dispatch("SAPI.SpVoice"), pywintypes
    except pywintypes.com_error as exc:
        raise SpeechError("Windows SAPI could not start its local speech engine.") from exc


def generate_narration(
    text: str, destination: Path, preferred_voice: str | None = None
) -> tuple[Path, str, float]:
    normalized = text.strip()
    if not normalized or len(normalized) > 12000:
        raise SpeechError("Narration must contain 1-12,000 characters.")
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SpeechError("Could not create the local narration output folder.") from exc
    with _com_initialized():
        voice, pywintypes = _create_voice()
        voices = voice.GetVoices()
        descriptions = [
            (voices.Item(index).GetDescription(), voices.Item(index))
            for index in range(voices.Count)
        ]
        if not descriptions:
            raise SpeechError("No offline Windows speech voices are installed.")
        selected_name = ""
        selected = None
        if preferred_voice:
            match = next(
                (
                    (name, token)
                    for name, token in descriptions
                    if name.casefold() == preferred_voice.casefold()
                ),
                None,
            )
            if match is None:
                raise SpeechError(
                    f"The configured Windows voice {preferred_voice!r} is not installed."
                )
            selected_name, selected = match
        else:
            selected_name, selected = next(
                (
                    (name, token)
                    for name, token in descriptions
                    if "english" in name.casefold()
                ),
                descriptions[0],
            )
        voice.Voice = selected
        voice.Rate = 0
        stream = _create_voice_stream()
        try:
            stream.Open(str(destination), 3, False)
            voice.AudioOutputStream = stream
            voice.Speak(normalized, 0)
        except (OSError, pywintypes.com_error) as exc:
            raise SpeechError("Windows SAPI could not write the narration WAV.") from exc
        finally:
            try:
                stream.Close()
            except pywintypes.com_error as exc:
                raise SpeechError("Windows SAPI could not close the narration WAV.") from exc
    if not destination.is_file() or destination.stat().st_size <= 44:
        raise SpeechError("Windows SAPI produced a missing or empty narration file.")
    try:
        with wave.open(str(destination), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
            if audio.getnchannels() not in {1, 2} or duration <= 0:
                raise SpeechError("Windows SAPI produced an invalid audio stream.")
    except (wave.Error, OSError) as exc:
        raise SpeechError("Windows SAPI did not produce a valid WAV file.") from exc
    return destination, selected_name, duration


def _create_voice_stream():
    try:
        import pywintypes
        import win32com.client

    except ImportError as exc:
        raise SpeechError("Windows SAPI file output is unavailable.") from exc
    try:
        return win32com.client.Dispatch("SAPI.SpFileStream")
    except pywintypes.com_error as exc:
        raise SpeechError("Windows SAPI file output is unavailable.") from exc
