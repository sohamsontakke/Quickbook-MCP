"""
QuickBooks OAuth2 Authentication Module
Handles the full OAuth2 flow: authorization, token exchange, and token refresh.
"""

import os
import base64
import logging
import requests
from pathlib import Path
from urllib.parse import urlencode
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Load .env from the project root (same directory as this file's parent)
from dotenv import load_dotenv
_env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=_env_path, override=True)

# QuickBooks OAuth2 endpoints
OAUTH2_BASE_URL = "https://appcenter.intuit.com/connect/oauth2"
TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"

# QuickBooks API base URLs
SANDBOX_BASE_URL = "https://sandbox-quickbooks.api.intuit.com/v3/company"
PRODUCTION_BASE_URL = "https://quickbooks.api.intuit.com/v3/company"

# OAuth2 scopes
SCOPES = [
    "com.intuit.quickbooks.accounting",
    "com.intuit.quickbooks.payment"
]


def _get_credentials() -> tuple[str, str, str]:
    """Retrieve OAuth2 credentials from environment variables."""
    client_id = os.getenv("QUICKBOOKS_CLIENT_ID")
    client_secret = os.getenv("QUICKBOOKS_CLIENT_SECRET")
    redirect_uri = os.getenv("QUICKBOOKS_REDIRECT_URI")

    if not client_id or not client_secret or not redirect_uri:
        raise ValueError(
            "Missing required environment variables: "
            "QUICKBOOKS_CLIENT_ID, QUICKBOOKS_CLIENT_SECRET, QUICKBOOKS_REDIRECT_URI"
        )
    return client_id, client_secret, redirect_uri


def _get_base_url() -> str:
    """Return the appropriate API base URL based on environment."""
    env = os.getenv("QUICKBOOKS_ENVIRONMENT", "sandbox").lower()
    return PRODUCTION_BASE_URL if env == "production" else SANDBOX_BASE_URL


def get_authorization_url(state: Optional[str] = None) -> str:
    """
    Build the OAuth2 authorization URL.
    
    Args:
        state: Optional CSRF state parameter for security
        
    Returns:
        str: Full authorization URL
    """
    client_id, _, redirect_uri = _get_credentials()

    params = {
        "client_id": client_id,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "redirect_uri": redirect_uri,
        "state": state or "quickbooks_mcp_auth"
    }

    auth_url = f"{OAUTH2_BASE_URL}?{urlencode(params)}"
    logger.info("Authorization URL generated successfully")
    return auth_url


def exchange_authorization_code(auth_code: str, realm_id: str) -> dict[str, Any]:
    """
    Exchange the authorization code for access and refresh tokens.
    
    Args:
        auth_code: Authorization code from the OAuth2 callback
        realm_id: QuickBooks company/realm ID
        
    Returns:
        dict: Token response containing access_token, refresh_token, expires_in
    """
    client_id, client_secret, redirect_uri = _get_credentials()

    # Build Basic Auth header (Base64 encoded client_id:client_secret)
    credentials = f"{client_id}:{client_secret}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()

    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json"
    }

    payload = {
        "grant_type": "authorization_code",
        "code": auth_code,
        "redirect_uri": redirect_uri
    }

    response = requests.post(TOKEN_URL, headers=headers, data=payload, timeout=30)

    if response.status_code != 200:
        logger.error(f"Token exchange failed: {response.status_code} - {response.text}")
        raise Exception(f"Token exchange failed: {response.status_code} - {response.text}")

    token_data = response.json()
    token_data["realm_id"] = realm_id

    logger.info(f"Tokens obtained for realm_id: {realm_id}")
    return token_data


def refresh_tokens(refresh_token: str) -> dict[str, Any]:
    """
    Refresh the access token using a refresh token.
    QuickBooks access tokens expire after 1 hour; refresh tokens last 100 days.
    
    Args:
        refresh_token: The refresh token from initial authorization
        
    Returns:
        dict: New token data
    """
    client_id, client_secret, _ = _get_credentials()

    credentials = f"{client_id}:{client_secret}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()

    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json"
    }

    payload = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    }

    response = requests.post(TOKEN_URL, headers=headers, data=payload, timeout=30)

    if response.status_code != 200:
        logger.error(f"Token refresh failed: {response.status_code} - {response.text}")
        raise Exception(f"Token refresh failed: {response.status_code} - {response.text}")

    logger.info("Access token refreshed successfully")
    return response.json()


def revoke_token(token: str) -> bool:
    """
    Revoke an access or refresh token.
    
    Args:
        token: The token to revoke
        
    Returns:
        bool: True if revocation was successful
    """
    client_id, client_secret, _ = _get_credentials()

    credentials = f"{client_id}:{client_secret}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()

    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json"
    }

    payload = {"token": token}

    response = requests.post(REVOKE_URL, headers=headers, data=payload, timeout=30)

    if response.status_code == 200:
        logger.info("Token revoked successfully")
        return True

    logger.error(f"Token revocation failed: {response.status_code}")
    return False


def make_api_request(
    access_token: str,
    realm_id: str,
    endpoint: str,
    method: str = "GET",
    entity_id: Optional[str] = None,
    payload: Optional[dict] = None,
    params: Optional[dict] = None
) -> dict[str, Any]:
    """
    Make an authenticated request to the QuickBooks API.
    
    Args:
        access_token: Valid OAuth2 access token
        realm_id: QuickBooks company/realm ID
        endpoint: API endpoint (e.g., 'customer', 'invoice')
        method: HTTP method (GET, POST)
        entity_id: Optional entity ID for specific resource retrieval
        payload: Optional request body for POST requests
        params: Optional query parameters
        
    Returns:
        dict: API response data
    """
    base_url = _get_base_url()

    if entity_id:
        url = f"{base_url}/{realm_id}/{endpoint}/{entity_id}"
    else:
        url = f"{base_url}/{realm_id}/{endpoint}"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    # Default query params
    query_params = {"minorversion": "65"}
    if params:
        query_params.update(params)

    logger.debug(f"API Request: {method} {url}")

    if method.upper() == "GET":
        response = requests.get(url, headers=headers, params=query_params, timeout=30)
    elif method.upper() == "POST":
        response = requests.post(url, headers=headers, json=payload, params=query_params, timeout=30)
    else:
        raise ValueError(f"Unsupported HTTP method: {method}")

    if response.status_code == 401:
        raise Exception("Unauthorized: Access token may be expired. Please refresh the token.")

    if response.status_code not in (200, 201):
        logger.error(f"API request failed: {response.status_code} - {response.text}")
        raise Exception(f"API request failed: {response.status_code} - {response.text}")

    return response.json()


def run_query(
    access_token: str,
    realm_id: str,
    query: str
) -> dict[str, Any]:
    """
    Run a QuickBooks Query Language (SQL-like) query.
    
    Args:
        access_token: Valid OAuth2 access token
        realm_id: QuickBooks company/realm ID
        query: SQL-like query string (e.g., "SELECT * FROM Customer")
        
    Returns:
        dict: Query results
    """
    base_url = _get_base_url()
    url = f"{base_url}/{realm_id}/query"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json"
    }

    params = {
        "query": query,
        "minorversion": "65"
    }

    response = requests.get(url, headers=headers, params=params, timeout=30)

    if response.status_code == 401:
        raise Exception("Unauthorized: Access token may be expired. Please refresh the token.")

    if response.status_code != 200:
        logger.error(f"Query failed: {response.status_code} - {response.text}")
        raise Exception(f"Query failed: {response.status_code} - {response.text}")

    return response.json()


def _get_report(
    access_token: str,
    realm_id: str,
    report_name: str,
    params: dict[str, Any]
) -> dict[str, Any]:
    """
    Get a QuickBooks report.
    
    Args:
        access_token: Valid OAuth2 access token
        realm_id: QuickBooks company/realm ID
        report_name: Name of the report (e.g., 'ProfitAndLoss')
        params: Report parameters (start_date, end_date, etc.)
        
    Returns:
        dict: Report data
    """
    base_url = _get_base_url()
    url = f"{base_url}/{realm_id}/reports/{report_name}"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json"
    }

    # Build query parameters
    query_params = {"minorversion": "65"}
    query_params.update(params)

    response = requests.get(url, headers=headers, params=query_params, timeout=30)

    if response.status_code == 401:
        raise Exception("Unauthorized: Access token may be expired. Please refresh the token.")

    if response.status_code != 200:
        logger.error(f"Report request failed: {response.status_code} - {response.text}")
        raise Exception(f"Report request failed: {response.status_code} - {response.text}")

    return response.json()
