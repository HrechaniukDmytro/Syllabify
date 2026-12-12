import os
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from typing import Literal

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
_ESPEAK_IGNORED_SYMBOLS = frozenset(";:=~_%|#- \t\r\n")
_ESPEAK_STRESS_MARKERS = {
    "'": "1",
    ",": "2",
    "%": "0",
}
_ESPEAK_TO_ARPABET = {
    # 3-character rhotic / centering diphthongs
    "i@3": "IH R",
    "I@3": "IH R",
    "U@3": "UH R",
    "e@3": "EH R",
    "O@3": "AO R",
    "o@3": "AO R",
    # 2-character diphthongs, centering vowels, syllabic sequences, and affricates
    "U@": "UH R",
    "I@": "IH R",
    "i@": "IY AH",
    "e@": "EH R",
    "O@": "AO R",
    "o@": "AO R",
    "A@": "AA R",
    "3:": "ER",
    "3#": "ER",
    "@L": "AH L",
    "@m": "AH M",
    "@n": "AH N",
    "@U": "OW",
    "oU": "OW",
    "i:": "IY",
    "i#": "IY",
    "i2": "IY",
    "u:": "UW",
    "u#": "UW",
    "u2": "UW",
    "A:": "AA",
    "A#": "AA",
    "O:": "AO",
    "O2": "AO",
    "O#": "AO",
    "0:": "AO",
    "aI": "AY",
    "aU": "AW",
    "OI": "OY",
    "eI": "EY",
    "e:": "EY",
    "o:": "AO",
    "aa": "AE",
    "a#": "AH",
    "a:": "AA",
    "@2": "AH",
    "@#": "AH",
    "I2": "IH",
    "I#": "IH",
    "E:": "EH",
    "E2": "EH",
    "E#": "EH",
    "U#": "UH",
    "U2": "UH",
    "tS": "CH",
    "dZ": "JH",
    # 1-character vowels
    "3": "ER",
    "i": "IY",
    "u": "UW",
    "A": "AA",
    "O": "AO",
    "V": "AH",
    "Q": "AA",
    "0": "AA",
    "{": "AE",
    "a": "AE",
    "@": "AH",
    "I": "IH",
    "E": "EH",
    "e": "EH",
    "U": "UH",
    "o": "OW",
    "y": "UW",
    # 1-character consonants and glottal stop
    "?": "",
    "b": "B",
    "c": "K",
    "C": "HH",
    "d": "D",
    "D": "DH",
    "f": "F",
    "g": "G",
    "h": "HH",
    "j": "Y",
    "J": "N Y",
    "k": "K",
    "l": "L",
    "L": "L",
    "m": "M",
    "n": "N",
    "N": "NG",
    "p": "P",
    "q": "K",
    "r": "R",
    "R": "R",
    "s": "S",
    "S": "SH",
    "t": "T",
    "T": "TH",
    "v": "V",
    "w": "W",
    "W": "W",
    "x": "K",
    "X": "K",
    "z": "Z",
    "Z": "ZH",
}
_RHOTIC_DIPHTHONG_TOKENS = frozenset(
    {
        "i@3",
        "I@3",
        "U@3",
        "e@3",
        "O@3",
        "o@3",
        "U@",
        "I@",
        "e@",
        "O@",
        "o@",
        "A@",
    }
)
_ESPEAK_PHONEME_TOKENS = tuple(
    sorted(_ESPEAK_TO_ARPABET, key=len, reverse=True)
)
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


def _tokenize_espeak_chunk(chunk: str) -> tuple[str, ...]:
    """Tokenize an eSpeak NG chunk using greedy longest-match first."""
    tokens: list[str] = []
    position = 0
    while position < len(chunk):
        phoneme = next(
            (
                candidate
                for candidate in _ESPEAK_PHONEME_TOKENS
                if chunk.startswith(candidate, position)
            ),
            None,
        )
        if phoneme is not None:
            tokens.append(phoneme)
            position += len(phoneme)
            continue

        symbol = chunk[position]
        if symbol in _ESPEAK_STRESS_MARKERS:
            tokens.append(symbol)
            position += 1
            continue

        # Safely ignore palatalization, duration, tie, and any unrecognized
        # service modifier so OOV words never crash the parser.
        position += 1

    return tuple(tokens)


def _parse_espeak_output(output: str) -> tuple[str, ...]:
    """Convert raw eSpeak NG `-x --sep=|` output into stressed ARPAbet phones."""
    phonemes: list[str] = []
    stress = "0"
    pending_rhotic_r = False

    for chunk in output.strip().split("|"):
        if not chunk:
            continue

        for token in _tokenize_espeak_chunk(chunk):
            if token in _ESPEAK_STRESS_MARKERS:
                stress = _ESPEAK_STRESS_MARKERS[token]
                continue

            phoneme_group = _ESPEAK_TO_ARPABET[token]
            if not phoneme_group:
                continue

            is_rhotic_diphthong = token in _RHOTIC_DIPHTHONG_TOKENS
            for phoneme in phoneme_group.split():
                if (
                    pending_rhotic_r
                    and not is_rhotic_diphthong
                    and phoneme == "R"
                ):
                    pending_rhotic_r = False
                    continue

                pending_rhotic_r = False
                if phoneme in _ARPABET_VOWEL_BASES:
                    phonemes.append(f"{phoneme.lower()}{stress}")
                    stress = "0"
                else:
                    phonemes.append(phoneme.lower())

            if is_rhotic_diphthong:
                pending_rhotic_r = True

    if not phonemes or not any(
        phoneme.rstrip("012").upper() in _ARPABET_VOWEL_BASES
        for phoneme in phonemes
    ):
        raise EspeakPhonemizationError(
            "eSpeak NG did not return a usable English pronunciation."
        )

    return tuple(phonemes)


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


def phonemize_english_word(
    word: str,
    *,
    voice: Literal["en-us", "en-gb"] = "en-us",
) -> tuple[str, ...]:
    executable = _find_espeak_ng()
    try:
        process = subprocess.run(
            [
                executable,
                "-q",
                "-v",
                voice,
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

    output = process.stdout.decode("utf-8", errors="replace")
    return _parse_espeak_output(output)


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
