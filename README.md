# Agyani Baba Studio

Education, entertainment and universal knowledge for everyone.

Official channel: [Agyani Baba](https://www.youtube.com/@AgyanSeVigyanTak).

## First connection (Windows, no additional paid service)

1. Install [Python 3.10 or newer](https://www.python.org/downloads/windows/) if it is not already installed. Use the official installer.
2. Download this repository as a ZIP and extract it. Keep your private Google Desktop OAuth `client_secret.json` in `Downloads/Agyanibaba/`, outside the extracted repository.
3. Double-click **START_STUDIO.cmd**. The launcher installs the free Google libraries into an isolated environment in your local app-data folder if needed.
4. Google opens in your browser. Select the Google account that owns the channel, then the **Agyani Baba** YouTube identity. Approve the read and upload permissions for your own OAuth app.
5. The window must report **CONNECTED SUCCESSFULLY** and the expected channel handle. The default action checks the connection only; it does not upload a video or publish anything.

If Google rejects authorization, confirm the YouTube Data API is enabled and your owning Google account is listed as a test user. If the wrong channel is selected or authorization expires, run `START_STUDIO.cmd --reauthorize` from Command Prompt inside the extracted folder. Google's external Testing status normally requires renewed consent after seven days. Do not change publishing status or pay for cloud resources to work around this.

## Private upload (only when a video is approved)

In Command Prompt within the extracted folder:

```cmd
START_STUDIO.cmd upload "C:\Videos\approved.mp4" --title "Your video title" --language hi --audience general --synthetic no
```

Choose the audience accurately for each video. Select `--synthetic yes` if realistic altered/synthetic media must be disclosed. Use `--description "Your video description"` as needed. The program verifies the selected channel again and requires you to type UPLOAD before transferring a file. All uploads are private, not scheduled, and do not notify subscribers. Review and publish manually in YouTube Studio. If a transfer fails, check Studio before retrying to avoid duplicates.

## Security

- Credentials and tokens must stay on the local computer; never share them or commit them.
- The token cache resides in the user's local app-data directory, not the repository.
- The OAuth request uses Google's Desktop app loopback flow with PKCE.
- Only YouTube read and upload scopes are requested. No account password is collected by this application.
- The public repository contains only source code, tests, and instructions. Nothing is hosted on a paid cloud service.
- Personal test authorization does not make ChatGPT itself an authenticated YouTube client. The locally running software is the authorized client.
- To revoke access, use your Google Account's third-party access controls and remove the local token cache.

## Development

Run the offline tests with Python 3.10+ (no API credentials required):

```sh
python -m unittest discover -s tests -v
```

The tests use simulated API responses; real OAuth authorization and uploads must be verified on the channel owner's computer. This initial version does not generate videos or handle live broadcasts.

Official documentation: [Google Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app), [YouTube upload API](https://developers.google.com/youtube/v3/guides/uploading_a_video).
