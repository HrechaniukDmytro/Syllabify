import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from syllabify_core import (
    CorpusFormatError,
    EspeakPhonemizationError,
    EspeakNGUnavailableError,
    SpeechSynthesisError,
    transcribe_word,
)

_INSUFFICIENCY_PHONEMES = (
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


class FrontendFallbackTests(TestCase):
    def test_serves_spa_routes_but_does_not_fallback_for_api_paths(self):
        with TemporaryDirectory() as frontend_dist:
            Path(frontend_dist, "index.html").write_text(
                "<div id='root'></div>",
                encoding="utf-8",
            )
            with override_settings(FRONTEND_DIST_DIR=Path(frontend_dist)):
                response = self.client.get("/words/beautiful/")
                api_response = self.client.get("/api/not-found/")
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response["Content-Type"], "text/html")
                    self.assertContains(
                        response,
                        "<div id='root'></div>",
                        html=True,
                    )
                    self.assertEqual(api_response.status_code, 404)
                finally:
                    response.close()


class DesktopCorsTests(APITestCase):
    def test_allows_tauri_origins_to_call_the_api(self):
        for origin in ("http://tauri.localhost", "tauri://localhost"):
            with self.subTest(origin=origin):
                response = self.client.options(
                    "/api/history/",
                    HTTP_ORIGIN=origin,
                    HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
                )

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    response["Access-Control-Allow-Origin"],
                    origin,
                )


class PronunciationEndpointTests(APITestCase):
    url = "/api/pronunciation/"

    def test_returns_ipa_for_a_known_word(self):
        response = self.client.post(
            self.url,
            {"word": "beautiful"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["word"], "beautiful")
        self.assertEqual(response.data["pronunciation_source"], "dictionary")
        self.assertTrue(response.data["ipa"])
        self.assertNotIn("*", response.data["ipa"])
        self.assertEqual(response.data["syllabified_ipa"], "ˈbju.tə.fəl")
        self.assertEqual(
            response.data["syllables"],
            [
                {"ipa": "ˈbju", "cv_pattern": "CCV"},
                {"ipa": "tə", "cv_pattern": "CV"},
                {"ipa": "fəl", "cv_pattern": "CVC"},
            ],
        )
        self.assertGreaterEqual(len(response.data["alternatives"]), 2)
        self.assertTrue(
            all(
                alternative["probability"] >= 0
                and alternative["syllables"]
                for alternative in response.data["alternatives"]
            )
        )

    def test_returns_multiple_syllabification_alternatives_for_secret(self):
        response = self.client.post(
            self.url,
            {"word": "secret"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data["alternatives"]), 2)
        self.assertTrue(
            any(
                [syllable["cv_pattern"] for syllable in alternative["syllables"]]
                == ["CV", "CCVC"]
                for alternative in response.data["alternatives"]
            )
        )

    def test_rejects_an_invalid_word(self):
        response = self.client.post(
            self.url,
            {"word": "two words"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["detail"],
            "Введи одне англійське слово літерами A-Z.",
        )

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        return_value=_INSUFFICIENCY_PHONEMES,
    )
    def test_estimates_pronunciation_for_a_word_missing_from_the_dictionary(
        self,
        phonemize,
    ):
        response = self.client.post(
            self.url,
            {"word": "insufficiency"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["pronunciation_source"], "g2p")
        self.assertEqual(response.data["ipa"], "ɪnsəˈfɪʃənsi")
        phonemize.assert_called_once_with("insufficiency")

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        side_effect=EspeakNGUnavailableError("Install eSpeak NG."),
    )
    def test_requires_espeak_for_g2p_fallback(self, _phonemize):
        response = self.client.post(
            self.url,
            {"word": "insufficiency"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertIn("Install eSpeak NG.", response.data["detail"])

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        side_effect=EspeakPhonemizationError("Unsupported phoneme."),
    )
    def test_reports_when_g2p_cannot_estimate_a_pronunciation(self, _phonemize):
        response = self.client.post(
            self.url,
            {"word": "insufficiency"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("Unsupported phoneme.", response.data["detail"])

    def test_requires_a_word(self):
        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("word", response.data)

    def test_reports_a_misconfigured_crf_corpus(self):
        with patch(
            "pronunciation_api.views.transcribe_word",
            side_effect=CorpusFormatError("Corpus file was not found."),
        ):
            response = self.client.post(
                self.url,
                {"word": "beautiful"},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertIn("Corpus file was not found.", response.data["detail"])

    def test_saves_and_returns_pronunciation_history(self):
        first_response = self.client.post(
            self.url,
            {"word": "beautiful"},
            format="json",
        )
        history_response = self.client.get("/api/history/")

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(history_response.status_code, status.HTTP_200_OK)
        self.assertEqual(history_response.data["history"][0]["word"], "beautiful")
        self.assertEqual(
            history_response.data["history"][0]["cv_sequence"],
            ["CCV", "CV", "CVC"],
        )
        self.assertEqual(
            history_response.data["history"][0]["pronunciation_source"],
            "dictionary",
        )

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        return_value=_INSUFFICIENCY_PHONEMES,
    )
    def test_persists_g2p_source_in_pronunciation_history(self, _phonemize):
        self.client.post(
            self.url,
            {"word": "insufficiency"},
            format="json",
        )

        history = self.client.get("/api/history/").data["history"][0]

        self.assertEqual(history["pronunciation_source"], "g2p")

    def test_clears_pronunciation_history(self):
        self.client.post(self.url, {"word": "beautiful"}, format="json")
        response = self.client.delete("/api/history/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get("/api/history/").data["history"],
            [],
        )


class PronunciationAudioEndpointTests(APITestCase):
    url = "/api/pronunciation/audio/"

    @patch(
        "pronunciation_api.views.synthesize_pronunciation",
        return_value=b"wav",
    )
    def test_returns_wav_audio_for_a_known_word(self, synthesize):
        response = self.client.post(
            self.url,
            {"word": "beautiful"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "audio/wav")
        self.assertEqual(
            response["Content-Disposition"],
            'inline; filename="beautiful.wav"',
        )
        self.assertEqual(response.content, b"wav")
        synthesize.assert_called_once()

    @patch("pronunciation_api.views.synthesize_phonemes", return_value=b"wav")
    def test_returns_audio_for_a_selected_syllable(self, synthesize):
        response = self.client.post(
            self.url,
            {"word": "beautiful", "syllable_index": 2},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "audio/wav")
        synthesize.assert_called_once_with(("t", "ah0"))

    @patch("pronunciation_api.views.synthesize_syllables", return_value=b"wav")
    def test_returns_audio_for_a_selected_syllabification_alternative(
        self,
        synthesize,
    ):
        alternative = transcribe_word("secret").alternatives[1]
        expected_syllables = tuple(
            syllable.arpabet_phonemes
            for syllable in alternative.syllables
        )
        response = self.client.post(
            self.url,
            {"word": "secret", "alternative_index": 2},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "audio/wav")
        self.assertEqual(
            response["Content-Disposition"],
            'inline; filename="secret-alternative-2.wav"',
        )
        synthesize.assert_called_once_with(expected_syllables)

    def test_rejects_an_alternative_index_outside_the_word(self):
        response = self.client.post(
            self.url,
            {"word": "secret", "alternative_index": 100},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("варіанти поділу", response.data["detail"])

    @patch("pronunciation_api.views.synthesize_phonemes", return_value=b"wav")
    def test_returns_audio_for_a_syllable_in_a_selected_alternative(
        self,
        synthesize,
    ):
        syllable = transcribe_word("secret").alternatives[1].syllables[0]
        response = self.client.post(
            self.url,
            {
                "word": "secret",
                "alternative_index": 2,
                "syllable_index": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        synthesize.assert_called_once_with(syllable.arpabet_phonemes)

    def test_rejects_a_syllable_index_outside_the_word(self):
        response = self.client.post(
            self.url,
            {"word": "beautiful", "syllable_index": 4},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("лише 3 склади", response.data["detail"])

    def test_requires_a_positive_syllable_index(self):
        response = self.client.post(
            self.url,
            {"word": "beautiful", "syllable_index": 0},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("syllable_index", response.data)

    def test_rejects_an_invalid_word(self):
        response = self.client.post(
            self.url,
            {"word": "two words"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["detail"],
            "Введи одне англійське слово літерами A-Z.",
        )

    def test_reports_when_espeak_ng_is_unavailable(self):
        with patch(
            "pronunciation_api.views.synthesize_pronunciation",
            side_effect=EspeakNGUnavailableError("Install eSpeak NG."),
        ):
            response = self.client.post(
                self.url,
                {"word": "beautiful"},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertIn("Install eSpeak NG.", response.data["detail"])

    def test_reports_when_audio_generation_fails(self):
        with patch(
            "pronunciation_api.views.synthesize_pronunciation",
            side_effect=SpeechSynthesisError("Audio generation failed."),
        ):
            response = self.client.post(
                self.url,
                {"word": "beautiful"},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_502_BAD_GATEWAY,
        )
        self.assertIn("Audio generation failed.", response.data["detail"])

    def test_reports_a_misconfigured_crf_corpus(self):
        with patch(
            "pronunciation_api.views.transcribe_word",
            side_effect=CorpusFormatError("Corpus file was not found."),
        ):
            response = self.client.post(
                self.url,
                {"word": "beautiful"},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertIn("Corpus file was not found.", response.data["detail"])


class CVStatisticsEndpointTests(APITestCase):
    url = "/api/cv-statistics/"

    def test_reports_a_misconfigured_crf_corpus(self):
        with patch(
            "pronunciation_api.views.analyze_words",
            side_effect=CorpusFormatError("Corpus file was not found."),
        ):
            response = self.client.post(
                self.url,
                {"words": ["beautiful"]},
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertIn("Corpus file was not found.", response.data["detail"])

    def test_returns_sequence_frequency_and_syllable_intervals(self):
        response = self.client.post(
            self.url,
            {"words": ["beautiful", "computer"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_syllables"], 6)
        self.assertEqual(
            response.data["syllable_sequence"],
            ["CCV", "CV", "CVC", "CVC", "CCV", "CV"],
        )
        self.assertEqual(
            response.data["frequencies"],
            [
                {
                    "pattern": "CCV",
                    "count": 2,
                    "positions": [1, 5],
                    "intervals": [4],
                },
                {
                    "pattern": "CV",
                    "count": 2,
                    "positions": [2, 6],
                    "intervals": [4],
                },
                {
                    "pattern": "CVC",
                    "count": 2,
                    "positions": [3, 4],
                    "intervals": [1],
                },
            ],
        )

    def test_rejects_empty_or_oversized_lists(self):
        empty_response = self.client.post(
            self.url,
            {"words": []},
            format="json",
        )
        oversized_response = self.client.post(
            self.url,
            {"words": ["beautiful"] * 51},
            format="json",
        )

        self.assertEqual(
            empty_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            oversized_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_rejects_invalid_words(self):
        invalid_response = self.client.post(
            self.url,
            {"words": ["beautiful", "two words"]},
            format="json",
        )

        self.assertEqual(
            invalid_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            invalid_response.data["detail"],
            "Введи список окремих англійських слів літерами A-Z.",
        )

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        return_value=_INSUFFICIENCY_PHONEMES,
    )
    def test_analyzes_word_lists_with_g2p_fallback(self, _phonemize):
        response = self.client.post(
            self.url,
            {"words": ["beautiful", "insufficiency"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [word["pronunciation_source"] for word in response.data["words"]],
            ["dictionary", "g2p"],
        )

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        side_effect=EspeakPhonemizationError("Unsupported phoneme."),
    )
    def test_reports_g2p_errors_for_word_lists(self, _phonemize):
        response = self.client.post(
            self.url,
            {"words": ["beautiful", "insufficiency"]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_502_BAD_GATEWAY,
        )
        self.assertIn("Unsupported phoneme.", response.data["detail"])

    def test_exports_the_sequence_and_frequency_data_as_csv(self):
        response = self.client.post(
            f"{self.url}csv/",
            {"words": ["beautiful", "computer"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn(
            'attachment; filename="syllabify-cv-statistics.csv"',
            response["Content-Disposition"],
        )
        self.assertTrue(response.content.startswith(b"\xef\xbb\xbf"))

        rows = list(
            csv.reader(StringIO(response.content.decode("utf-8-sig")))
        )
        self.assertEqual(
            rows[0],
            [
                "word",
                "word_ipa",
                "pronunciation_source",
                "syllable_index",
                "sequence_position",
                "syllable_ipa",
                "cv_pattern",
                "pattern_frequency",
                "pattern_positions",
                "pattern_intervals",
            ],
        )
        self.assertEqual(len(rows), 7)
        self.assertEqual(
            [row[6] for row in rows[1:]],
            ["CCV", "CV", "CVC", "CVC", "CCV", "CV"],
        )
        self.assertEqual(rows[1][7:], ["2", "1;5", "4"])
        self.assertEqual(rows[4][7:], ["2", "3;4", "1"])

    def test_exports_the_json_report_as_a_download(self):
        report_response = self.client.post(
            self.url,
            {"words": ["beautiful", "computer"]},
            format="json",
        )
        export_response = self.client.post(
            f"{self.url}json/",
            {"words": ["beautiful", "computer"]},
            format="json",
        )

        self.assertEqual(export_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            export_response["Content-Type"],
            "application/json",
        )
        self.assertIn(
            'attachment; filename="syllabify-cv-statistics.json"',
            export_response["Content-Disposition"],
        )
        self.assertEqual(export_response.data, report_response.data)

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        side_effect=EspeakPhonemizationError("Unsupported phoneme."),
    )
    def test_json_export_reports_g2p_failures(self, _phonemize):
        response = self.client.post(
            f"{self.url}json/",
            {"words": ["beautiful", "qzxqzx"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("Unsupported phoneme.", response.data["detail"])

    @patch(
        "syllabify_core.speech.phonemize_english_word",
        side_effect=EspeakPhonemizationError("Unsupported phoneme."),
    )
    def test_csv_export_reports_g2p_failures(self, _phonemize):
        response = self.client.post(
            f"{self.url}csv/",
            {"words": ["beautiful", "qzxqzx"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("Unsupported phoneme.", response.data["detail"])
