import subprocess
import wave
from io import BytesIO
from pathlib import Path

import pytest

import syllabify_core.speech as speech
from syllabify_core import (
    EspeakPhonemizationError,
    EspeakNGUnavailableError,
    SpeechSynthesisError,
    arpabet_to_espeak,
    synthesize_pronunciation,
    synthesize_syllables,
    transcribe_word,
)


def test_maps_arpabet_stress_and_vowels_to_espeak_phonemes():
    result = transcribe_word("beautiful")

    assert result.arpabet_phonemes == (
        "b",
        "y",
        "uw1",
        "t",
        "ah0",
        "f",
        "ah0",
        "l",
    )
    assert arpabet_to_espeak(result.arpabet_phonemes) == "[[bj'u:t%@f%@l]]"


def test_maps_rhotic_vowels_and_secondary_stress():
    assert arpabet_to_espeak(("ER0", "AH2")) == "[[%3,V]]"


def test_phonemizes_word_to_arpabet_with_espeak(monkeypatch):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    process_calls = []

    def fake_run(command, **kwargs):
        process_calls.append((command, kwargs))
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=b"I|n|s|@|f|'I|S|@|n|s|i\n",
            stderr=b"",
        )

    monkeypatch.setattr(speech.subprocess, "run", fake_run)

    assert speech.phonemize_english_word("insufficiency") == (
        "ih0",
        "n",
        "s",
        "ah0",
        "f",
        "ih1",
        "sh",
        "ah0",
        "n",
        "s",
        "iy0",
    )
    command, kwargs = process_calls[0]
    assert command[command.index("-v") + 1] == "en-us"
    assert kwargs["input"] == b"insufficiency\n"


def test_rejects_unrecognized_espeak_phonemes(monkeypatch):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=b"unknown\n",
            stderr=b"",
        ),
    )

    with pytest.raises(EspeakPhonemizationError, match="unsupported phoneme"):
        speech.phonemize_english_word("insufficiency")


@pytest.mark.parametrize(
    "phonemes",
    [(), ("Q",), ("AH",), ("B0",)],
)
def test_rejects_unsupported_or_malformed_arpabet(phonemes):
    with pytest.raises(ValueError):
        arpabet_to_espeak(phonemes)


def test_synthesizes_to_a_complete_wav_file(monkeypatch):
    pronunciation = transcribe_word("beautiful")
    wav_data = b"\x00" * 4
    wav_header = (
        b"RIFF"
        + (36 + len(wav_data)).to_bytes(4, "little")
        + b"WAVE"
        + b"fmt "
        + (16).to_bytes(4, "little")
        + b"\x01\x00\x01\x00"
        + (22050).to_bytes(4, "little")
        + (44100).to_bytes(4, "little")
        + b"\x02\x00\x10\x00"
        + b"data"
        + len(wav_data).to_bytes(4, "little")
        + wav_data
    )

    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")

    def fake_run(command, **kwargs):
        output_path = Path(command[command.index("-w") + 1])
        output_path.write_bytes(wav_header)
        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(speech.subprocess, "run", fake_run)

    audio = synthesize_pronunciation(pronunciation)

    assert audio == wav_header


def test_synthesizes_syllables_with_silence_between_them(monkeypatch):
    segment = BytesIO()
    with wave.open(segment, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(22050)
        audio.writeframes(b"\x01\x00" * 2)

    calls = []

    def fake_synthesize(phonemes):
        calls.append(tuple(phonemes))
        return segment.getvalue()

    monkeypatch.setattr(speech, "synthesize_phonemes", fake_synthesize)

    combined = synthesize_syllables((("S", "IY1"), ("K", "R", "IH0", "T")))

    with wave.open(BytesIO(combined), "rb") as audio:
        pause_frames = round(22050 * 0.18)
        frames = audio.readframes(audio.getnframes())

    assert calls == [("S", "IY1"), ("K", "R", "IH0", "T")]
    assert len(frames) == (4 + pause_frames * 2 + 4)
    assert frames[4 : 4 + pause_frames * 2] == bytes(pause_frames * 2)


def test_rejects_empty_syllable_audio_input():
    with pytest.raises(ValueError, match="non-empty syllable"):
        synthesize_syllables((("S",), ()))


def test_reports_when_espeak_ng_is_not_installed(monkeypatch):
    monkeypatch.setenv("ESPEAK_NG_PATH", "missing-espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: None)

    with pytest.raises(EspeakNGUnavailableError):
        synthesize_pronunciation(transcribe_word("beautiful"))


def test_rejects_audio_without_a_valid_wav_header(monkeypatch):
    pronunciation = transcribe_word("beautiful")
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")

    def fake_run(command, **kwargs):
        output_path = Path(command[command.index("-w") + 1])
        output_path.write_bytes(b"not wav")
        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(speech.subprocess, "run", fake_run)

    with pytest.raises(SpeechSynthesisError, match="invalid WAV"):
        synthesize_pronunciation(pronunciation)
