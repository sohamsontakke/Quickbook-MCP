# QuickBooks MCP Server + AI Agent

A **Model Context Protocol (MCP)** server that exposes QuickBooks Online as tools, paired with a **Google ADK AI Agent** that lets you interact with your QuickBooks data using natural language.

---

## Project Structure

```
quickbook-mcp/
├── quickbooks_mcp/          # MCP Server
│   ├── tools/
│   │   ├── auth.py          # OAuth2 flow (authorization, token exchange, refresh)
│   │   ├── customer.py      # Customer tools
│   │   ├── invoice.py       # Invoice tools
│   │   ├── payment.py       # Payment tools
│   │   └── reports.py       # Financial report tools
│   ├── mcp_server.py        # Main FastAPI + MCP server
│   ├── oauth_callback.py    # Local OAuth2 callback handler
│   ├── refresh_token.py     # Standalone token refresh utility
│   ├── requirements.txt
│   └── .env                 # Your credentials (never commit this)
│
└── quickbook_agent/         # Google ADK Agent
    ├── agent.py             # Root agent definition
    ├── __init__.py
    └── .env                 # Agent credentials (never commit this)
```

---

## Features

### MCP Server Tools (17 total)

| Category | Tools |
|----------|-------|
| Company | `get_company_info` |
| Customers | `list_customers`, `search_customers`, `get_customer`, `create_customer` |
| Invoices | `list_invoices`, `get_invoice`, `create_invoice`, `send_invoice_email` |
| Payments | `list_payments`, `get_payment` |
| Bills | `list_outstanding_bills`, `get_bill` |
| Accounts | `list_accounts` |
| Reports | `get_profit_and_loss`, `get_balance_sheet`, `get_ar_aging_report` |

### AI Agent
- Natural language interface to all QuickBooks tools
- Powered by **Google Gemini 2.0 Flash** via Vertex AI
- Built with **Google ADK (Agent Development Kit)**

---

## Prerequisites

- Python 3.11+
- A [QuickBooks Developer account](https://developer.intuit.com/) with a sandbox or production app
- Google Cloud project with Vertex AI enabled (for the agent)

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/quickbook-mcp.git
cd quickbook-mcp
```

### 2. Install dependencies

```bash
cd quickbooks_mcp
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the `.env` template and fill in your credentials:

```bash
# quickbooks_mcp/.env
QUICKBOOKS_CLIENT_ID=your_client_id
QUICKBOOKS_CLIENT_SECRET=your_client_secret
QUICKBOOKS_REDIRECT_URI=http://localhost:8080/callback
QUICKBOOKS_ENVIRONMENT=sandbox

# Populated after OAuth2 flow:
QUICKBOOKS_ACCESS_TOKEN=
QUICKBOOKS_REFRESH_TOKEN=
QUICKBOOKS_REALM_ID=
```

```bash
# quickbook_agent/.env
QUICKBOOKS_CLIENT_ID=your_client_id
QUICKBOOKS_CLIENT_SECRET=your_client_secret
GOOGLE_CLOUD_PROJECT=your_gcp_project
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_GENAI_USE_VERTEXAI=TRUE
```

### 4. Run the OAuth2 flow

Start the callback server in one terminal:

```bash
cd quickbooks_mcp
python oauth_callback.py
```

Then start the MCP server and use `get_auth_url` to get your authorization URL, open it in a browser, and authorize the app. Tokens are saved to `.env` automatically.

### 5. Start the MCP server

```bash
cd quickbooks_mcp
uvicorn mcp_server:app --host 127.0.0.1 --port 8000 --reload
```

The server will be available at `http://127.0.0.1:8000`.

### 6. Run the AI Agent

```bash
cd quickbook_agent
adk web
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Server status and tool list |
| `GET` | `/refresh-token` | Manually refresh the access token |
| `POST` | `/call` | Call any MCP tool by name |
| `GET` | `/sse` | SSE endpoint for MCP clients |

### Example: Call a tool directly

```bash
curl -X POST http://127.0.0.1:8000/call \
  -H "Content-Type: application/json" \
  -d '{"name": "list_customers", "arguments": {"max_results": 10}}'
```

---

## Token Management

QuickBooks access tokens expire after **1 hour**. The server handles this automatically:
- On any `401` response, it refreshes the token and retries
- Updated tokens are saved back to `.env`
- You can also manually refresh via `GET /refresh-token`

---

## Security

- Never commit your `.env` files — they are listed in `.gitignore`
- Get credentials from [Intuit Developer Dashboard](https://developer.intuit.com/app/developer/dashboard)
- Use sandbox credentials for development and testing

---

## License

MIT
