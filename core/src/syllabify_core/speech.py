import os
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path

from syllabify_core.pronunciation import Pronunciation


class EspeakNGUnavailableError(RuntimeError):
    """Raised when the eSpeak NG executable cannot be found."""


class SpeechSynthesisError(RuntimeError):
    """Raised when eSpeak NG cannot produce a valid WAV file."""


class EspeakPhonemizationError(RuntimeError):
    """Raised when eSpeak NG cannot convert a word to phonemes."""


_ARPABET_TO_ESPEAK = {
    "aa": "A:",
    "ae": "a",
    "ao": "O:",
    "aw": "aU",
    "ay": "aI",
    "b": "b",
    "ch": "tS",
    "d": "d",
    "dh": "D",
    "eh": "E",
    "ey": "eI",
    "f": "f",
    "g": "g",
    "hh": "h",
    "ih": "I",
    "iy": "i:",
    "jh": "dZ",
    "k": "k",
    "l": "l",
    "m": "m",
    "n": "n",
    "ng": "N",
    "ow": "oU",
    "oy": "OI",
    "p": "p",
    "r": "r",
    "s": "s",
    "sh": "S",
    "t": "t",
    "th": "T",
    "uh": "U",
    "uw": "u:",
    "v": "v",
    "w": "w",
    "y": "j",
    "z": "z",
    "zh": "Z",
}
_STRESS_MARKERS = {
    "0": "%",
    "1": "'",
    "2": ",",
}
_ARPABET_VOWELS = {
    "aa",
    "ae",
    "ah",
    "ao",
    "aw",
    "ay",
    "eh",
    "er",
    "ey",
    "ih",
    "iy",
    "ow",
    "oy",
    "uh",
    "uw",
}
_ESPEAK_TIMEOUT_SECONDS = 30
_SYLLABLE_PAUSE_SECONDS = 0.18
_ESPEAK_TO_ARPABET = {
    "a": "AE",
    "aa": "AE",
    "A:": "AA",
    "aI": "AY",
    "aU": "AW",
    "a#": "AH",
    "@": "AH",
    "@L": "AH L",
    "V": "AH",
    "E": "EH",
    "eI": "EY",
    "I": "IH",
    "I#": "IH",
    "i": "IY",
    "i:": "IY",
    "U": "UH",
    "u:": "UW",
    "3": "ER",
    "3:": "ER",
    "O:": "AO",
    "O@": "AO R",
    "o@": "AO R",
    "oU": "OW",
    "OI": "OY",
    "b": "B",
    "tS": "CH",
    "d": "D",
    "D": "DH",
    "f": "F",
    "g": "G",
    "h": "HH",
    "dZ": "JH",
    "k": "K",
    "l": "L",
    "m": "M",
    "n": "N",
    "N": "NG",
    "p": "P",
    "r": "R",
    "s": "S",
    "S": "SH",
    "t": "T",
    "T": "TH",
    "v": "V",
    "w": "W",
    "j": "Y",
    "z": "Z",
    "Z": "ZH",
}
_ARPABET_VOWEL_BASES = {
    "AA",
    "AE",
    "AH",
    "AO",
    "AW",
    "AY",
    "EH",
    "ER",
    "EY",
    "IH",
    "IY",
    "OW",
    "OY",
    "UH",
    "UW",
}


def arpabet_to_espeak(phonemes: Sequence[str]) -> str:
    if not phonemes:
        raise ValueError("At least one ARPAbet phoneme is required.")

    converted: list[str] = []
    for token in phonemes:
        normalized = token.lower()
        stress = normalized[-1] if normalized[-1:] in {"0", "1", "2"} else None
        base = normalized[:-1] if stress is not None else normalized

        if base in _ARPABET_VOWELS:
            if stress is None:
                raise ValueError(f"Vowel phoneme {token!r} is missing stress.")
            if base == "ah":
                symbol = "@" if stress == "0" else "V"
            elif base == "er":
                symbol = "3" if stress == "0" else "3:"
            else:
                symbol = _ARPABET_TO_ESPEAK[base]
            converted.append(_STRESS_MARKERS[stress] + symbol)
            continue

        if stress is not None:
            raise ValueError(f"Consonant phoneme {token!r} cannot have stress.")

        symbol = _ARPABET_TO_ESPEAK.get(base)
        if symbol is None:
            raise ValueError(f"Unknown ARPAbet phoneme: {token!r}.")
        converted.append(symbol)

    return f"[[{''.join(converted)}]]"


def synthesize_pronunciation(pronunciation: Pronunciation) -> bytes:
    return synthesize_phonemes(pronunciation.arpabet_phonemes)


def phonemize_english_word(word: str) -> tuple[str, ...]:
    executable = _find_espeak_ng()
    try:
        process = subprocess.run(
            [
                executable,
                "-q",
                "-v",
                "en-us",
                "-x",
                "--sep=|",
                "--stdin",
                "-b",
                "1",
            ],
            input=f"{word}\n".encode("utf-8"),
            capture_output=True,
            timeout=_ESPEAK_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError as error:
        raise EspeakNGUnavailableError(
            "The configured eSpeak NG executable could not be started."
        ) from error
    except subprocess.TimeoutExpired as error:
        raise EspeakPhonemizationError(
            "eSpeak NG timed out while estimating a pronunciation."
        ) from error
    except OSError as error:
        raise EspeakPhonemizationError(
            f"Could not run eSpeak NG: {error}"
        ) from error

    if process.returncode != 0:
        detail = process.stderr.decode("utf-8", errors="replace").strip()
        message = detail or f"eSpeak NG exited with status {process.returncode}."
        raise EspeakPhonemizationError(message)

    tokens = process.stdout.decode("utf-8", errors="replace").strip().split("|")
    phonemes: list[str] = []
    for token in tokens:
        if not token:
            continue

        stress = "0"
        if token[0] in {"'", ","}:
            stress = "1" if token[0] == "'" else "2"
            token = token[1:]

        if token == "I2":
            token = "I"
        if token.endswith("#") and token != "a#":
            token = token[:-1]

        phoneme_group = _ESPEAK_TO_ARPABET.get(token)
        if phoneme_group is None:
            raise EspeakPhonemizationError(
                f"eSpeak NG returned an unsupported phoneme: {token!r}."
            )

        for phoneme in phoneme_group.split():
            if phoneme in _ARPABET_VOWEL_BASES:
                phonemes.append(f"{phoneme.lower()}{stress}")
                stress = "0"
            else:
                if stress != "0":
                    raise EspeakPhonemizationError(
                        "eSpeak NG marked stress on a consonant phoneme."
                    )
                phonemes.append(phoneme.lower())

    if not phonemes or not any(
        phoneme.rstrip("012").upper() in _ARPABET_VOWEL_BASES
        for phoneme in phonemes
    ):
        raise EspeakPhonemizationError(
            "eSpeak NG did not return a usable English pronunciation."
        )

    return tuple(phonemes)


def synthesize_phonemes(phonemes: Sequence[str]) -> bytes:
    executable = _find_espeak_ng()
    phoneme_input = arpabet_to_espeak(phonemes)

    with tempfile.TemporaryDirectory() as temporary_directory:
        output_path = Path(temporary_directory) / "pronunciation.wav"
        try:
            process = subprocess.run(
                [
                    executable,
                    "-v",
                    "en-us",
                    "-w",
                    str(output_path),
                    "--stdin",
                    "-b",
                    "1",
                ],
                input=phoneme_input.encode("utf-8"),
                capture_output=True,
                timeout=_ESPEAK_TIMEOUT_SECONDS,
                check=False,
            )
        except FileNotFoundError as error:
            raise EspeakNGUnavailableError(
                "The configured eSpeak NG executable could not be started."
            ) from error
        except subprocess.TimeoutExpired as error:
            raise SpeechSynthesisError(
                "eSpeak NG timed out while generating audio."
            ) from error
        except OSError as error:
            raise SpeechSynthesisError(
                f"Could not run eSpeak NG: {error}"
            ) from error

        if process.returncode != 0:
            detail = process.stderr.decode("utf-8", errors="replace").strip()
            message = detail or f"eSpeak NG exited with status {process.returncode}."
            raise SpeechSynthesisError(message)

        try:
            audio = output_path.read_bytes()
        except OSError as error:
            raise SpeechSynthesisError(
                f"Could not read the generated WAV file: {error}"
            ) from error

    if (
        len(audio) < 44
        or audio[:4] != b"RIFF"
        or audio[8:12] != b"WAVE"
        or int.from_bytes(audio[4:8], "little") + 8 != len(audio)
    ):
        raise SpeechSynthesisError("eSpeak NG returned an invalid WAV file.")

    return audio


def synthesize_syllables(
    syllable_phonemes: Sequence[Sequence[str]],
) -> bytes:
    syllables = tuple(tuple(phonemes) for phonemes in syllable_phonemes)
    if not syllables or any(not phonemes for phonemes in syllables):
        raise ValueError("At least one non-empty syllable is required.")

    segments = tuple(synthesize_phonemes(phonemes) for phonemes in syllables)
    output = BytesIO()
    audio_format: tuple[int, int, int, str] | None = None

    with wave.open(output, "wb") as combined:
        for index, segment in enumerate(segments):
            try:
                with wave.open(BytesIO(segment), "rb") as syllable_audio:
                    parameters = syllable_audio.getparams()
                    current_format = (
                        parameters.nchannels,
                        parameters.sampwidth,
                        parameters.framerate,
                        parameters.comptype,
                    )
                    if parameters.comptype != "NONE" or parameters.nframes == 0:
                        raise SpeechSynthesisError(
                            "eSpeak NG returned unsupported or empty syllable audio."
                        )

                    if audio_format is None:
                        audio_format = current_format
                        combined.setnchannels(parameters.nchannels)
                        combined.setsampwidth(parameters.sampwidth)
                        combined.setframerate(parameters.framerate)
                    elif current_format != audio_format:
                        raise SpeechSynthesisError(
                            "eSpeak NG returned incompatible audio formats."
                        )

                    frames = syllable_audio.readframes(parameters.nframes)
                    expected_size = (
                        parameters.nframes
                        * parameters.nchannels
                        * parameters.sampwidth
                    )
                    if len(frames) != expected_size:
                        raise SpeechSynthesisError(
                            "eSpeak NG returned incomplete syllable audio."
                        )

                    combined.writeframesraw(frames)
                    if index + 1 < len(segments):
                        pause_frames = round(
                            parameters.framerate * _SYLLABLE_PAUSE_SECONDS
                        )
                        silence_sample = (
                            b"\x80"
                            if parameters.sampwidth == 1
                            else bytes(parameters.sampwidth)
                        )
                        silence_frame = silence_sample * parameters.nchannels
                        combined.writeframesraw(silence_frame * pause_frames)
            except (EOFError, wave.Error) as error:
                raise SpeechSynthesisError(
                    "eSpeak NG returned WAV data that could not be combined."
                ) from error

    return output.getvalue()


def _find_espeak_ng() -> str:
    executable = os.environ.get("ESPEAK_NG_PATH", "espeak-ng")
    resolved_executable = shutil.which(executable)
    if resolved_executable is not None:
        return resolved_executable
    if Path(executable).is_file():
        return executable
    raise EspeakNGUnavailableError(
        "Install eSpeak NG or set the ESPEAK_NG_PATH environment variable."
    )
