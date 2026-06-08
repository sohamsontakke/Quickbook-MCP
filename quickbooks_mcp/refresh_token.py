import os
import requests
import base64
from dotenv import load_dotenv, set_key

load_dotenv()

client_id = os.getenv("QUICKBOOKS_CLIENT_ID")
client_secret = os.getenv("QUICKBOOKS_CLIENT_SECRET")
refresh_token = os.getenv("QUICKBOOKS_REFRESH_TOKEN")

url = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"

credentials = f"{client_id}:{client_secret}"
encoded_credentials = base64.b64encode(
    credentials.encode()
).decode()

headers = {
    "Accept": "application/json",
    "Authorization": f"Basic {encoded_credentials}",
    "Content-Type": "application/x-www-form-urlencoded"
}

payload = {
    "grant_type": "refresh_token",
    "refresh_token": refresh_token
}

response = requests.post(
    url,
    headers=headers,
    data=payload
)

print(response.status_code)
print(response.json())