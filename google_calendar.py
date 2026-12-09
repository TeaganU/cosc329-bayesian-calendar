from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# Allow event changes and read the calendar list used for calendar selection.
CALENDAR_SCOPES = (
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
)


class CalendarAuthenticationError(RuntimeError):
    pass


def _save_token(credentials, token_path):
    token_path.write_text(credentials.to_json(), encoding="utf-8")


def authenticate_google_calendar(
    credentials_path="credentials.json", token_path="token.json"
):
    """Return authorized Google credentials for the planner."""
    credentials_path = Path(credentials_path)
    token_path = Path(token_path)
    credentials = None

    if token_path.exists():
        try:
            credentials = Credentials.from_authorized_user_file(
                token_path, CALENDAR_SCOPES
            )
        except (OSError, ValueError):
            # A damaged local token should be replaced through sign-in.
            credentials = None

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            _save_token(credentials, token_path)
            return credentials
        except RefreshError:
            # Revoked access requires a fresh sign-in.
            token_path.unlink(missing_ok=True)

    if not credentials_path.exists():
        raise CalendarAuthenticationError(
            "Google Calendar is not configured. Add credentials.json from "
            "Google Cloud, then connect again."
        )

    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            credentials_path, CALENDAR_SCOPES
        )
        credentials = flow.run_local_server(port=0)
    except (OSError, ValueError) as error:
        raise CalendarAuthenticationError(
            "Google Calendar sign-in could not start. Check credentials.json."
        ) from error

    _save_token(credentials, token_path)
    return credentials


def build_google_calendar_service(
    credentials_path="credentials.json", token_path="token.json"
):
    """Build the Google Calendar service after authentication."""
    credentials = authenticate_google_calendar(credentials_path, token_path)
    return build(
        "calendar", "v3", credentials=credentials, cache_discovery=False
    )
