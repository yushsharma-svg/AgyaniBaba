import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import studio

HANDLE = studio.EXPECTED_HANDLE
CHANNEL = {"id": "example_channel", "snippet": {"title": "Agyani Baba"}}


def service_for(channel=CHANNEL, target=CHANNEL):
    service = MagicMock()
    def channel_list(**kwargs):
        items = [target] if "forHandle" in kwargs else ([channel] if channel else [])
        result = Mock()
        result.execute.return_value = {"items": items}
        return result
    service.channels.return_value.list.side_effect = channel_list
    return service


class StudioTests(unittest.TestCase):
    def test_explicit_file_exists(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "client_secret.json"
            path.write_text("{}")
            self.assertEqual(studio.find_client_file(path), path)

    def test_missing_credentials(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(studio.StudioError):
                studio.find_client_file(Path(d) / "missing.json")

    def test_desktop_credentials_validated(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "client_secret.json"
            doc = {"installed": {"client_id": "example.apps.googleusercontent.com",
                                 "client_secret": "not-a-real-secret", "auth_uri": studio.AUTH_URI,
                                 "token_uri": studio.TOKEN_URI}}
            path.write_text(json.dumps(doc))
            self.assertEqual(studio.validate_client(path), doc)

    def test_wrong_oauth_endpoint_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "client_secret.json"
            path.write_text(json.dumps({"installed": {"client_id": "example.apps.googleusercontent.com",
                "client_secret": "fake", "auth_uri": "https://example.org/auth", "token_uri": studio.TOKEN_URI}}))
            with self.assertRaises(studio.StudioError):
                studio.validate_client(path)

    def test_web_credentials_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "client_secret.json"
            path.write_text('{"web":{}}')
            with self.assertRaises(studio.StudioError):
                studio.validate_client(path)

    def test_token_write_is_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "local" / "youtube_token.json"
            studio.save_token(path, '{"token":"fake"}')
            studio.save_token(path, '{"token":"replacement-fake"}')
            self.assertEqual(json.loads(path.read_text())["token"], "replacement-fake")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_verify_correct_channel(self):
        self.assertEqual(studio.verify_channel(service_for(), HANDLE), CHANNEL)

    def test_verify_wrong_channel(self):
        with self.assertRaisesRegex(studio.StudioError, "Wrong YouTube channel"):
            studio.verify_channel(service_for(channel={"id": "another_channel"}), HANDLE)

    def test_missing_channel(self):
        with self.assertRaises(studio.StudioError):
            studio.verify_channel(service_for(channel=None), HANDLE)

    def test_private_payload_and_classification(self):
        body = studio.video_body("नमस्ते", "Example", "hi", True, True)
        self.assertEqual(body["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": True,
                                         "containsSyntheticMedia": True})
        self.assertEqual(body["snippet"]["categoryId"], "27")

    def test_invalid_title(self):
        for title in ["", " ", "x" * 101, "<title>"]:
            with self.subTest(title=title), self.assertRaises(studio.StudioError):
                studio.video_body(title, "", "hi", False, False)

    def test_description_byte_limit(self):
        with self.assertRaises(studio.StudioError):
            studio.video_body("title", "अ" * 2000, "hi", False, False)

    def test_connection_default_does_not_upload(self):
        fake = service_for()
        with patch.object(studio, "find_client_file", return_value=Path("fake.json")), patch.object(
                studio, "connect", return_value=(fake, CHANNEL)):
            self.assertEqual(studio.main([]), 0)
            fake.videos.assert_not_called()

    def test_upload_cancellation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"example")
            service = service_for()
            body = studio.video_body("Title", "", "hi", False, False)
            result = studio.upload_private(service, HANDLE, path, body, CHANNEL, confirm=lambda _: "")
            self.assertIsNone(result)
            service.videos.assert_not_called()

    def test_public_or_scheduled_upload_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"example")
            for status in [{"privacyStatus": "public"}, {"privacyStatus": "private", "publishAt": "example"}]:
                with self.subTest(status=status), self.assertRaises(studio.StudioError):
                    studio.upload_private(service_for(), HANDLE, path, {"status": status}, CHANNEL)

    def test_wrong_channel_blocks_upload(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"example")
            service = service_for(channel={"id": "wrong"})
            with self.assertRaises(studio.StudioError):
                studio.upload_private(service, HANDLE, path, studio.video_body("Title", "", "hi", False, False), CHANNEL)
            service.videos.assert_not_called()

    def test_confirmed_private_upload(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"example")
            service = service_for()
            media = Mock()
            progress = Mock()
            progress.progress.return_value = 0.5
            service.videos.return_value.insert.return_value.next_chunk.side_effect = [
                (progress, None), (None, {"id": "example_video"})]
            body = studio.video_body("Title", "", "hi", False, True)
            result = studio.upload_private(service, HANDLE, path, body, CHANNEL, confirm=lambda _: "UPLOAD",
                                           media_factory=Mock(return_value=media))
            self.assertEqual(result, "example_video")
            service.videos.return_value.insert.assert_called_once_with(part="snippet,status", body=body,
                                                                       media_body=media, notifySubscribers=False)


if __name__ == "__main__":
    unittest.main()
