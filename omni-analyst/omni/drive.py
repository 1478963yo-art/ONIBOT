import io
import logging

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from omni import config

log = logging.getLogger(__name__)


def _credentials() -> Credentials:
    creds = Credentials.from_authorized_user_file(config.GOOGLE_TOKEN_FILE, config.SCOPES) if os_token_exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save(creds)
        return creds
    if creds and creds.valid:
        return creds
    flow = InstalledAppFlow.from_client_secrets_file(config.GOOGLE_CREDENTIALS_FILE, config.SCOPES)
    creds = flow.run_local_server(port=0)
    _save(creds)
    return creds


def os_token_exists() -> bool:
    from pathlib import Path

    return Path(config.GOOGLE_TOKEN_FILE).exists()


def _save(creds: Credentials) -> None:
    with open(config.GOOGLE_TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(creds.to_json())


def _service():
    return build("drive", "v3", credentials=_credentials())


def find_csv_files(query: str, limit: int = 10) -> list[dict]:
    safe = query.replace("'", "")
    clauses = [f"name contains '{safe}'", "mimeType != 'application/vnd.google-apps.folder'", "trashed = false"]
    service = _service()
    results = (
        service.files()
        .list(q=" and ".join(clauses), pageSize=limit, fields="files(id, name, mimeType, size)")
        .execute()
    )
    return results.get("files", [])


def download_file(file_id: str, name: str) -> str:
    config.DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = config.DOWNLOADS_DIR / name
    service = _service()
    request = service.files().get_media(fileId=file_id)
    with io.FileIO(dest, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
            log.info("download %s: %d%%", name, int(status.progress() * 100) if status else 0)
    return str(dest)
