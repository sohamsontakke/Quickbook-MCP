"""
QuickBooks OAuth2 Callback Server
A lightweight HTTP server to handle the OAuth2 redirect and capture the authorization code.

Run this BEFORE starting the OAuth2 flow:
    python oauth_callback.py

Then visit the URL from get_auth_url() in your browser.
After authorization, this server captures the code and realm_id automatically.
"""

import os
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from dotenv import load_dotenv, set_key

load_dotenv()

CALLBACK_PORT = 8080
ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Handles the OAuth2 callback from QuickBooks."""

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path != "/callback":
            self._send_response(404, "Not Found")
            return

        params = parse_qs(parsed.query)

        # Check for errors
        if "error" in params:
            error = params["error"][0]
            error_desc = params.get("error_description", ["Unknown error"])[0]
            self._send_html(
                f"<h1>Authorization Failed</h1><p>{error}: {error_desc}</p>",
                status=400
            )
            print(f"\n[ERROR] Authorization failed: {error} - {error_desc}")
            return

        # Extract the authorization code and realm_id
        auth_code = params.get("code", [None])[0]
        realm_id = params.get("realmId", [None])[0]
        state = params.get("state", [None])[0]

        if not auth_code or not realm_id:
            self._send_html(
                "<h1>Error</h1><p>Missing code or realmId in callback.</p>",
                status=400
            )
            return

        print(f"\n[SUCCESS] Authorization code received!")
        print(f"  Auth Code : {auth_code[:20]}...")
        print(f"  Realm ID  : {realm_id}")
        print(f"  State     : {state}")

        # Exchange code for tokens
        try:
            from tools.auth import exchange_authorization_code
            tokens = exchange_authorization_code(auth_code, realm_id)

            access_token = tokens.get("access_token", "")
            refresh_token = tokens.get("refresh_token", "")
            expires_in = tokens.get("expires_in", 3600)

            print(f"\n[SUCCESS] Tokens obtained!")
            print(f"  Access Token  : {access_token[:20]}...")
            print(f"  Refresh Token : {refresh_token[:20]}...")
            print(f"  Expires In    : {expires_in} seconds")

            # Save tokens to .env file
            set_key(ENV_FILE, "QUICKBOOKS_ACCESS_TOKEN", access_token)
            set_key(ENV_FILE, "QUICKBOOKS_REFRESH_TOKEN", refresh_token)
            set_key(ENV_FILE, "QUICKBOOKS_REALM_ID", realm_id)

            print(f"\n[INFO] Tokens saved to .env file")
            print("[INFO] You can now start the MCP server: python server.py")

            self._send_html(
                """
                <h1>✅ Authorization Successful!</h1>
                <p>Your QuickBooks account has been connected.</p>
                <p>Tokens have been saved to your <code>.env</code> file.</p>
                <p>You can close this window and start the MCP server.</p>
                <pre style="background:#f4f4f4;padding:10px">
Realm ID: {realm_id}
Access Token: {access_token_preview}...
Refresh Token: {refresh_token_preview}...
                </pre>
                """.format(
                    realm_id=realm_id,
                    access_token_preview=access_token[:20],
                    refresh_token_preview=refresh_token[:20]
                )
            )

        except Exception as e:
            print(f"\n[ERROR] Token exchange failed: {str(e)}")
            self._send_html(
                f"<h1>Token Exchange Failed</h1><p>{str(e)}</p>",
                status=500
            )

    def _send_html(self, body: str, status: int = 200):
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>QuickBooks OAuth2</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 600px; margin: 50px auto; padding: 20px; }}
        h1 {{ color: #2ca01c; }}
    </style>
</head>
<body>{body}</body>
</html>"""
        self._send_response(status, html, content_type="text/html")

    def _send_response(self, status: int, body: str, content_type: str = "text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, format, *args):
        # Suppress default HTTP server logs
        pass


def main():
    redirect_uri = os.getenv("QUICKBOOKS_REDIRECT_URI", f"http://localhost:{CALLBACK_PORT}/callback")
    port = int(redirect_uri.split(":")[-1].split("/")[0]) if ":" in redirect_uri else CALLBACK_PORT

    print("=" * 60)
    print("  QuickBooks OAuth2 Callback Server")
    print("=" * 60)
    print(f"\nListening on: http://localhost:{port}/callback")
    print("\nSteps to authorize:")
    print("  1. Keep this server running")
    print("  2. Start the MCP server: python server.py")
    print("  3. Call the 'get_auth_url' tool to get the authorization URL")
    print("  4. Open the URL in your browser and log in to QuickBooks")
    print("  5. Authorize the app — tokens will be saved automatically")
    print("\nPress Ctrl+C to stop.\n")

    server = HTTPServer(("localhost", port), OAuthCallbackHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Callback server stopped.")


if __name__ == "__main__":
    main()
