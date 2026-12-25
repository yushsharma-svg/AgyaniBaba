"""Local YouTube connector for Agyani Baba; no cloud hosting or paid APIs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

SCOPES = (
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
)
EXPECTED_HANDLE = "@AgyanSeVigyanTak"
AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"


class StudioError(Exception):
    """A safe, actionable error message."""


def local_data_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "AgyaniBabaStudio"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "AgyaniBabaStudio"


def find_client_file(explicit: Path | None = None) -> Path:
    if explicit is not None:
        if explicit.is_file():
            return explicit
        raise StudioError("The selected credentials file does not exist.")
    candidates = [
        Path.home() / "Downloads" / "Agyanibaba" / "client_secret.json",
        local_data_dir() / "client_secret.json",
        Path.home() / "Downloads" / "client_secret.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    # Allow a custom Downloads location without making the user type a path.
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        try:
            selected = filedialog.askopenfilename(
                title="Select your Google Desktop OAuth credentials JSON",
                initialdir=str(Path.home() / "Downloads"),
                filetypes=[("Google credentials", "*.json")],
            )
        finally:
            root.destroy()
        if selected:
            return Path(selected)
    except Exception:
        pass
    raise StudioError("Credentials not found. Put client_secret.json in Downloads/Agyanibaba or use --credentials.")


def validate_client(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        installed = data["installed"]
        if not isinstance(installed, dict):
            raise ValueError
        if not installed["client_id"].endswith(".apps.googleusercontent.com"):
            raise ValueError
        if not isinstance(installed["client_secret"], str) or not installed["client_secret"]:
            raise ValueError
        if installed["auth_uri"] != AUTH_URI or installed["token_uri"] != TOKEN_URI:
            raise ValueError
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError):
        raise StudioError("Not a valid Google Desktop app credentials JSON. Select the downloaded desktop client file.") from None
    return {"installed": installed}


def save_token(token_path: Path, serialized: str) -> None:
    """Atomic, user-local token save; no token printed or stored in source tree."""
    token_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix="token-", suffix=".tmp", dir=token_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(serialized)
        os.replace(name, token_path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def verify_channel(service, handle: str) -> dict:
    """Fail closed unless the authenticated channel is the public target handle."""
    target = service.channels().list(part="id,snippet", forHandle=handle, maxResults=1).execute()
    targets = target.get("items", [])
    if len(targets) != 1 or not targets[0].get("id"):
        raise StudioError("Target YouTube handle could not be resolved. Check the channel handle.")
    mine = service.channels().list(part="id,snippet,statistics", mine=True, maxResults=50).execute()
    channels = mine.get("items", [])
    if len(channels) != 1 or channels[0].get("id") != targets[0]["id"]:
        raise StudioError(f"Wrong YouTube channel selected. No uploads performed. Run again with --reauthorize and choose {handle}.")
    return channels[0]


def connect(path: Path, handle: str, reauthorize: bool = False):
    # Google libraries are only loaded when the real connection is used.
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    config = validate_client(path)
    token_path = local_data_dir() / "youtube_token.json"
    creds = None
    if token_path.is_file() and not reauthorize:
        try:
            stored = json.loads(token_path.read_text(encoding="utf-8"))
            if (
                stored.get("client_id") == config["installed"]["client_id"]
                and stored.get("client_secret") == config["installed"]["client_secret"]
                and stored.get("token_uri") == TOKEN_URI
                and set(stored.get("scopes") or []) == set(SCOPES)
            ):
                creds = Credentials.from_authorized_user_info(stored, list(SCOPES))
                if not creds.valid and creds.refresh_token:
                    creds.refresh(Request())
                if not creds.valid:
                    creds = None
        except (OSError, ValueError, TypeError, RefreshError):
            creds = None
    if creds is None:
        print(f"Google will open in your browser. Choose the YouTube channel {handle}.")
        print("Review Google's access request and approve only if it is your own app.")
        flow = InstalledAppFlow.from_client_config(
            config, scopes=list(SCOPES), autogenerate_code_verifier=True
        )
        creds = flow.run_local_server(
            host="127.0.0.1", port=0, open_browser=True,
            timeout_seconds=300, authorization_prompt_message="",
            success_message="Authorization received. Return to Agyani Baba Studio.",
            access_type="offline", prompt="consent select_account",
        )
    granted = getattr(creds, "granted_scopes", None)
    if not creds.has_scopes(list(SCOPES)) or (granted is not None and not set(SCOPES).issubset(granted)):
        raise StudioError("Both YouTube read and upload permissions must be granted. Try again with --reauthorize.")
    service = build("youtube", "v3", credentials=creds, cache_discovery=False)
    # Only save successful authorization for the intended channel.
    channel = verify_channel(service, handle)
    save_token(token_path, creds.to_json())
    return service, channel


def video_body(title: str, description: str, language: str, kids: bool, synthetic: bool) -> dict:
    title = title.strip()
    if not title or len(title) > 100 or "<" in title or ">" in title:
        raise StudioError("Enter a valid video title of 1 to 100 characters.")
    if len(description.encode("utf-8")) > 5000 or "<" in description or ">" in description:
        raise StudioError("Description must be at most 5,000 UTF-8 bytes and contain no angle brackets.")
    return {
        "snippet": {
            "title": title, "description": description,
            "categoryId": "27", "defaultLanguage": language,
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": kids,
            "containsSyntheticMedia": synthetic,
        },
    }


def upload_private(service, handle: str, path: Path, body: dict, channel: dict, confirm=input, media_factory=None) -> str | None:
    if not path.is_file() or path.stat().st_size == 0 or path.suffix.lower() not in {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}:
        raise StudioError("Choose an existing, non-empty supported video file.")
    if body.get("status", {}).get("privacyStatus") != "private" or "publishAt" in body["status"]:
        raise StudioError("Only private, unscheduled uploads are allowed.")
    if verify_channel(service, handle)["id"] != channel["id"]:
        raise StudioError("The selected channel changed. Upload cancelled.")
    print(f"Target: {handle} | File: {path.name} | Title: {body['snippet']['title']}")
    print("Visibility: PRIVATE. Nothing will be publicly published.")
    if confirm("Type UPLOAD to confirm, or press Enter to cancel: ").strip() != "UPLOAD":
        print("Cancelled. No upload was started.")
        return None
    if media_factory is None:
        from googleapiclient.http import MediaFileUpload
        media_factory = MediaFileUpload
    media = media_factory(str(path), chunksize=8 * 1024 * 1024, resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=False)
    result = None
    while result is None:
        progress, result = request.next_chunk(num_retries=5)
        if progress is not None:
            print(f"Uploaded {progress.progress():.0%}", flush=True)
    video_id = result.get("id")
    if not video_id:
        raise StudioError("Upload response did not include a video ID. Check YouTube Studio before retrying.")
    return video_id


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Agyani Baba Studio - local YouTube connection")
    parser.add_argument("--credentials", type=Path, help="Path to Desktop OAuth client JSON")
    parser.add_argument("--handle", default=EXPECTED_HANDLE, help="Expected YouTube handle")
    parser.add_argument("--reauthorize", action="store_true", help="Ask Google for a fresh sign-in")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("connect", help="Verify connection only (default)")
    upload = sub.add_parser("upload", help="Upload an approved local video privately")
    upload.add_argument("file", type=Path)
    upload.add_argument("--title", required=True)
    upload.add_argument("--description", default="")
    upload.add_argument("--language", choices=["hi", "en", "sa"], default="hi")
    upload.add_argument("--audience", choices=["kids", "general"], required=True)
    upload.add_argument("--synthetic", choices=["yes", "no"], required=True,
                        help="Disclose realistic altered or synthetic content when required")
    args = parser.parse_args(argv)
    try:
        body = None
        if args.command == "upload":
            body = video_body(args.title, args.description, args.language, args.audience == "kids", args.synthetic == "yes")
        path = find_client_file(args.credentials)
        service, channel = connect(path, args.handle, args.reauthorize)
        print("\nCONNECTED SUCCESSFULLY")
        print("Channel:", channel.get("snippet", {}).get("title", "[unnamed]"))
        print("Handle:", args.handle)
        print("Channel ID:", channel["id"])
        stats = channel.get("statistics", {})
        print("Videos:", stats.get("videoCount", "Not available"))
        if not stats.get("hiddenSubscriberCount", False):
            print("Subscribers:", stats.get("subscriberCount", "Not available"))
        if body is None:
            print("Read-only connection check complete. No videos uploaded or published.")
        else:
            video_id = upload_private(service, args.handle, args.file, body, channel)
            if video_id:
                print(f"Private upload completed. Review: https://studio.youtube.com/video/{video_id}/edit")
        return 0
    except StudioError as e:
        print(f"NOT COMPLETED: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        print("Cancelled. If an upload was underway, check YouTube Studio before retrying.")
    except ImportError:
        print("Google libraries missing. Use START_STUDIO.cmd to install the free dependencies.", file=sys.stderr)
    except Exception as e:
        # Never dump OAuth URLs, request headers, response bodies, tokens, or secrets.
        status = getattr(getattr(e, "resp", None), "status", None)
        print(f"NOT COMPLETED: {type(e).__name__}" + (f" (HTTP {status})" if status else "") + ".", file=sys.stderr)
        print("Check your internet connection, test-user email, enabled API and correct channel.", file=sys.stderr)
        print("If authorization expired, run START_STUDIO.cmd --reauthorize. If uploading, check Studio before retrying.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
