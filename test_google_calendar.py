import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from google.auth.exceptions import RefreshError

from google_calendar import (
    CALENDAR_SCOPES,
    CalendarAuthenticationError,
    authenticate_google_calendar,
    build_google_calendar_service,
)


class TestGoogleCalendarAuthentication(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        directory = Path(self.temporary_directory.name)
        self.credentials_path = directory / "credentials.json"
        self.token_path = directory / "token.json"

    def tearDown(self):
        self.temporary_directory.cleanup()

    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_uses_valid_saved_token(self, load_credentials):
        self.token_path.write_text("{}", encoding="utf-8")
        saved_credentials = Mock(valid=True)
        load_credentials.return_value = saved_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, saved_credentials)
        load_credentials.assert_called_once_with(
            self.token_path, CALENDAR_SCOPES
        )

    @patch("google_calendar.Request")
    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_refreshes_and_saves_expired_token(
        self, load_credentials, request_class
    ):
        self.token_path.write_text("old token", encoding="utf-8")
        saved_credentials = Mock(
            valid=False, expired=True, refresh_token="refresh token"
        )
        saved_credentials.to_json.return_value = "refreshed token"
        load_credentials.return_value = saved_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, saved_credentials)
        saved_credentials.refresh.assert_called_once_with(
            request_class.return_value
        )
        self.assertEqual(
            self.token_path.read_text(encoding="utf-8"), "refreshed token"
        )

    @patch("google_calendar.InstalledAppFlow.from_client_secrets_file")
    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_revoked_token_starts_fresh_sign_in(
        self, load_credentials, create_flow
    ):
        self.credentials_path.write_text("{}", encoding="utf-8")
        self.token_path.write_text("revoked token", encoding="utf-8")
        revoked_credentials = Mock(
            valid=False, expired=True, refresh_token="refresh token"
        )
        revoked_credentials.refresh.side_effect = RefreshError("revoked")
        load_credentials.return_value = revoked_credentials
        new_credentials = Mock()
        new_credentials.to_json.return_value = "new token"
        create_flow.return_value.run_local_server.return_value = new_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, new_credentials)
        create_flow.assert_called_once_with(
            self.credentials_path, CALENDAR_SCOPES
        )
        create_flow.return_value.run_local_server.assert_called_once_with(port=0)
        self.assertEqual(
            self.token_path.read_text(encoding="utf-8"), "new token"
        )

    def test_missing_configuration_has_clear_error(self):
        with self.assertRaisesRegex(
            CalendarAuthenticationError, "Add credentials.json"
        ):
            authenticate_google_calendar(
                self.credentials_path, self.token_path
            )

    @patch("google_calendar.build")
    @patch("google_calendar.authenticate_google_calendar")
    def test_builds_calendar_service(self, authenticate, build):
        credentials = Mock()
        authenticate.return_value = credentials
        service = Mock()
        build.return_value = service

        result = build_google_calendar_service(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, service)
        authenticate.assert_called_once_with(
            self.credentials_path, self.token_path
        )
        build.assert_called_once_with(
            "calendar", "v3", credentials=credentials, cache_discovery=False
        )


if __name__ == "__main__":
    unittest.main()
