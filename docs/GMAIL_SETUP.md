# Gmail API OAuth setup

Gmail integration now implements the local OAuth authorization-code flow, a random state/expiry check, encrypted-at-rest token storage, access-token refresh, send confirmation, inbox polling, and idempotent reply classification. Messages are only imported when the sender matches an email address already stored on a prospect. Replies are never automatically sent. The account owner must explicitly authorize Gmail API scopes.

## One-time Google setup

1. In Google Cloud Console, create/select a project and enable the Gmail API.
2. Configure the OAuth consent screen. For personal local use, use the supported test-user configuration and add your own Google account as a test user. Google may require verification or restrict Gmail scopes for a published app.
3. Create an OAuth client of type **Web application**.
4. Add this exact authorized redirect URI: `http://localhost:8000/api/settings/gmail-callback`
5. On Windows, set the client credentials in the environment for the account that starts the backend (never put the client secret in the app settings/database):

```bat
setx CH_GMAIL_CLIENT_ID "your-oauth-client-id"
setx CH_GMAIL_CLIENT_SECRET "your-oauth-client-secret"
setx CH_GMAIL_REDIRECT_URI "http://localhost:8000/api/settings/gmail-callback"
```

Restart the terminal and CLIENTHUNTER. The values can also be configured in the environment before starting Uvicorn. The backend creates `data/.gmail_token.key` and `data/.gmail_tokens.enc`; keep both private and back them up securely if you need to retain Gmail authorization. Deleting the key makes the token ciphertext unreadable; reconnect Gmail afterward. These files are excluded from Git.

6. In Settings, check the Gmail status and select **Connect Gmail with Google OAuth**. Review Google's requested Gmail send/read scopes and authorize the intended account. Google returns to localhost; the app exchanges the code, verifies the Gmail profile, encrypts tokens, and only then marks the connection active. No email is sent during connection.
7. Use **Sync inbox now** to import/classify matching replies. Or enable scheduler operations deliberately; inbox sync occurs only while automation is enabled and Gmail reports connected.

## Sending controls

Gmail send is still blocked unless the owner has enabled the appropriate channel and policy mode, passed score threshold, daily cap, quiet hours, suppression/opt-out, duplicate, and verification checks. The prospect must be marked **verified** by the owner before an external email can be sent. Provider-confirmed message IDs are required to report a send success. Begin in approval-first mode and test only with an address you control. Follow applicable law and Google terms; an API connection does not make bulk or unsolicited email permissible.

The OAuth client secret is never returned by the API. OAuth state is single-use and expires after ten minutes. Tokens are encrypted locally using a key stored with restrictive file permissions where supported. The key and encrypted token are on the same local machine, so this protects against casual file disclosure, not a compromised OS account; use full-disk encryption and a dedicated Windows account.
