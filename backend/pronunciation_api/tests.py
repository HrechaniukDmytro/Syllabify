from rest_framework import status
from rest_framework.test import APITestCase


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

    def test_reports_words_missing_from_the_pronunciation_dictionary(self):
        response = self.client.post(
            self.url,
            {"word": "qzxqzx"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("qzxqzx", response.data["detail"])

    def test_requires_a_word(self):
        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("word", response.data)
