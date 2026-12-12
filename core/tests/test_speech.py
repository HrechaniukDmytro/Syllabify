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


@pytest.mark.parametrize(
    ("word", "stdout", "expected"),
    [
        (
            "hrechaniuk",
            b"h|r|E|tS|'eI|n|I2|;|,V|k\r\n",
            ("hh", "r", "eh0", "ch", "ey1", "n", "ih0", "ah2", "k"),
        ),
        (
            "canyon",
            b"k|'a|n|I|;|@|n\r\n",
            ("k", "ae1", "n", "ih0", "ah0", "n"),
        ),
        (
            "modified",
            b"n;|~|t~|I\r\n",
            ("n", "t", "ih0"),
        ),
        (
            "raremodifiers",
            b"b|'|;|:=~_%|#|^-|'|{@|?|R|x|Q|V|N|Z|T|D|dZ|tS|@L|@m|@n|3:|O@|I@|e@|@U\r\n",
            (
                "b",
                "ae1",
                "ah0",
                "r",
                "k",
                "aa0",
                "ah0",
                "ng",
                "zh",
                "th",
                "dh",
                "jh",
                "ch",
                "ah0",
                "l",
                "ah0",
                "m",
                "ah0",
                "n",
                "er0",
                "ao0",
                "r",
                "ih0",
                "r",
                "eh0",
                "r",
                "ow0",
            ),
        ),
        (
            "fallbacksymbols",
            b"k|^*+/|'|E|![]|t\r\n",
            ("k", "eh1", "t"),
        ),
    ],
)
def test_ignores_espeak_notation_modifiers(monkeypatch, word, stdout, expected):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=stdout,
            stderr=b"",
        ),
    )

    assert speech.phonemize_english_word(word) == expected


@pytest.mark.parametrize("stdout", [b"", b"   \r\n", b"???\n", b";:=~_%|#\n", b"p|t|k\n"])
def test_rejects_unusable_espeak_output(monkeypatch, stdout):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=stdout,
            stderr=b"",
        ),
    )

    with pytest.raises(EspeakPhonemizationError, match="usable English pronunciation"):
        speech.phonemize_english_word("insufficiency")


@pytest.mark.parametrize(
    ("word", "voice", "stdout", "expected_phonemes"),
    [
        (
            "hrechaniuk",
            "en-us",
            b"h|r|E|tS|'eI|n|I2|;|,V|k\r\n",
            ("hh", "r", "eh0", "ch", "ey1", "n", "ih0", "ah2", "k"),
        ),
        (
            "hrechaniuk",
            "en-gb",
            b"h|r|E|tS|'eI|n|I|;|,V|k\r\n",
            ("hh", "r", "eh0", "ch", "ey1", "n", "ih0", "ah2", "k"),
        ),
        (
            "cybersecurity",
            "en-us",
            b"s|,aI|b|3|s|I#|k|j|'U@|r|I#|t#|i\r\n",
            ("s", "ay2", "b", "er0", "s", "ih0", "k", "y", "uh1", "r", "ih0", "t", "iy0"),
        ),
        (
            "cybersecurity",
            "en-gb",
            b"s|,aI|b|3|s|I2|k|j|'U@|r|I2|t|i\r\n",
            ("s", "ay2", "b", "er0", "s", "ih0", "k", "y", "uh1", "r", "ih0", "t", "iy0"),
        ),
        (
            "syllabifier",
            "en-us",
            b"s|'I|l|a#|b|,I|f|aI3\r\n",
            ("s", "ih1", "l", "ah0", "b", "ih2", "f", "ay0", "er0"),
        ),
        (
            "syllabifier",
            "en-gb",
            b"s|'I|l|a#|b|,I|f|aI@\r\n",
            ("s", "ih1", "l", "ah0", "b", "ih2", "f", "ay0", "ah0"),
        ),
        (
            "schwarzenegger",
            "en-us",
            b"S|w|'O@|z|@|n|,E|g|3\r\n",
            ("sh", "w", "ao1", "r", "z", "ah0", "n", "eh2", "g", "er0"),
        ),
        (
            "entrepreneurship",
            "en-us",
            b",0|n|t|r|I2|p|r|@|n|'U@|S|I|p\r\n",
            ("aa2", "n", "t", "r", "ih0", "p", "r", "ah0", "n", "uh1", "r", "sh", "ih0", "p"),
        ),
        (
            "entrepreneurship",
            "en-gb",
            b",0|n|t|r|I2|p|r|@|n|j|'U@|S|I|p\r\n",
            ("aa2", "n", "t", "r", "ih0", "p", "r", "ah0", "n", "y", "uh1", "r", "sh", "ih0", "p"),
        ),
        (
            "queueing",
            "en-us",
            b"k|j|'u:|I2|N\r\n",
            ("k", "y", "uw1", "ih0", "ng"),
        ),
        (
            "pure",
            "en-us",
            b"p|j|'U@\r\n",
            ("p", "y", "uh1", "r"),
        ),
        (
            "tour",
            "en-gb",
            b"t|'U@\r\n",
            ("t", "uh1", "r"),
        ),
        (
            "care",
            "en-gb",
            b"k|'e@\r\n",
            ("k", "eh1", "r"),
        ),
    ],
)
def test_phonemizes_oov_and_dialect_words(
    monkeypatch, word, voice, stdout, expected_phonemes
):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=stdout,
            stderr=b"",
        ),
    )

    assert speech.phonemize_english_word(word, voice=voice) == expected_phonemes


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
