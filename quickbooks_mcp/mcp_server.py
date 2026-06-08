from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP
import requests
import os
import base64
from dotenv import load_dotenv, set_key

# -------------------------------
# Load Environment Variables
# -------------------------------
load_dotenv()

ENV_FILE = ".env"

# -------------------------------
# Apps
# -------------------------------
app = FastAPI()
mcp = FastMCP("QuickBooks MCP Server")

# -------------------------------
# Config
# -------------------------------
QB_BASE_URL = "https://sandbox-quickbooks.api.intuit.com/v3/company"

CLIENT_ID     = os.getenv("QUICKBOOKS_CLIENT_ID")
CLIENT_SECRET = os.getenv("QUICKBOOKS_CLIENT_SECRET")
ACCESS_TOKEN  = os.getenv("QUICKBOOKS_ACCESS_TOKEN")
REFRESH_TOKEN = os.getenv("QUICKBOOKS_REFRESH_TOKEN")
REALM_ID      = os.getenv("QUICKBOOKS_REALM_ID")

print("REALM_ID:", REALM_ID)
print("ACCESS TOKEN EXISTS:", bool(ACCESS_TOKEN))
print("REFRESH TOKEN EXISTS:", bool(REFRESH_TOKEN))


# -------------------------------
# Request Model
# -------------------------------
class ToolRequest(BaseModel):
    name: str
    arguments: dict = {}


# ================================================================
# TOKEN REFRESH
# ================================================================

def refresh_access_token():
    global ACCESS_TOKEN, REFRESH_TOKEN

    print("\n========== REFRESHING TOKEN ==========")
    load_dotenv(override=True)

    _client_id     = os.getenv("QUICKBOOKS_CLIENT_ID")
    _client_secret = os.getenv("QUICKBOOKS_CLIENT_SECRET")
    _refresh_token = os.getenv("QUICKBOOKS_REFRESH_TOKEN")

    encoded = base64.b64encode(f"{_client_id}:{_client_secret}".encode()).decode()

    response = requests.post(
        "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
        headers={
            "Accept": "application/json",
            "Authorization": f"Basic {encoded}",
            "Content-Type": "application/x-www-form-urlencoded"
        },
        data={"grant_type": "refresh_token", "refresh_token": _refresh_token},
        timeout=30
    )

    print("REFRESH STATUS:", response.status_code)

    if response.status_code != 200:
        raise Exception(f"Token refresh failed: {response.text}")

    data = response.json()
    ACCESS_TOKEN  = data["access_token"]
    REFRESH_TOKEN = data["refresh_token"]

    set_key(ENV_FILE, "QUICKBOOKS_ACCESS_TOKEN",  ACCESS_TOKEN)
    set_key(ENV_FILE, "QUICKBOOKS_REFRESH_TOKEN", REFRESH_TOKEN)

    print("Tokens refreshed and saved to .env")
    print("======================================\n")
    return ACCESS_TOKEN


# ================================================================
# QB REQUEST HELPER
# ================================================================

def qb_request(endpoint: str, method: str = "GET", params: dict = None, body: dict = None):
    global ACCESS_TOKEN

    load_dotenv(override=True)
    ACCESS_TOKEN = os.getenv("QUICKBOOKS_ACCESS_TOKEN")

    if not ACCESS_TOKEN:
        return {"success": False, "error": "Missing QUICKBOOKS_ACCESS_TOKEN in .env"}

    url = f"{QB_BASE_URL}/{REALM_ID}/{endpoint}"
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    def do_request():
        return requests.request(
            method=method, url=url,
            headers=headers, params=params,
            json=body, timeout=30
        )

    try:
        resp = do_request()

        print(f"\n{'='*40}")
        print(f"URL   : {resp.url}")
        print(f"METHOD: {method}")
        print(f"STATUS: {resp.status_code}")
        print(f"BODY  : {resp.text[:800]}")
        print(f"{'='*40}\n")

        # Auto-refresh on 401
        if resp.status_code == 401:
            print("Token expired — refreshing automatically...")
            new_token = refresh_access_token()
            headers["Authorization"] = f"Bearer {new_token}"
            resp = do_request()
            print(f"RETRY STATUS: {resp.status_code}")

        if resp.status_code not in [200, 201]:
            return {"success": False, "status_code": resp.status_code, "error": resp.text}

        return resp.json()

    except requests.exceptions.Timeout:
        return {"success": False, "error": "Request timed out"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def qb_query(query: str):
    return qb_request("query", params={"query": query})


def extract(response: dict, entity: str):
    """Safely extract entity list from a QB query response."""
    if not response.get("success", True):
        return response
    items = response.get("QueryResponse", {}).get(entity, [])
    return {"success": True, "count": len(items), "data": items}


# ================================================================
# 1. COMPANY INFORMATION
# ================================================================

@mcp.tool()
def get_company_info():
    """
    Get the QuickBooks company profile and settings.
    Returns company name, address, phone, email, fiscal year, and other settings.
    """
    return qb_request(f"companyinfo/{REALM_ID}")


# ================================================================
# 2. CUSTOMERS
# ================================================================

@mcp.tool()
def list_customers(max_results: int = 20):
    """
    List all customers in QuickBooks.
    Returns customer ID, name, email, phone, and balance for each customer.
    max_results: Number of customers to return (default 20, max 100).
    """
    resp = qb_query(f"SELECT * FROM Customer MAXRESULTS {max_results}")
    return extract(resp, "Customer")


@mcp.tool()
def search_customers(name: str, max_results: int = 10):
    """
    Search for customers by name (partial match).
    name: Any part of the customer's display name to search for.
    Example: name="john" will find "John Smith", "John Doe", etc.
    """
    resp = qb_query(
        f"SELECT * FROM Customer WHERE DisplayName LIKE '%{name}%' MAXRESULTS {max_results}"
    )
    return extract(resp, "Customer")


@mcp.tool()
def get_customer(customer_id: str):
    """
    Get complete details of a single customer.
    customer_id: The QuickBooks customer ID (find it using list_customers or search_customers).
    """
    return qb_request(f"customer/{customer_id}")


@mcp.tool()
def create_customer(
    display_name: str,
    email: str = None,
    phone: str = None,
    company_name: str = None
):
    """
    Create a new customer in QuickBooks.
    display_name: REQUIRED. The name shown in QuickBooks (e.g. "John Smith" or "Acme Corp").
                  Must be unique — no two customers can have the same display name.
    email: Optional. Customer's email address (e.g. "john@example.com").
    phone: Optional. Customer's phone number (e.g. "9876543210").
    company_name: Optional. Business name if different from display_name.

    Example: Create a customer named "Raj Patel" with email "raj@example.com"
    """
    body = {"DisplayName": display_name}
    if email:
        body["PrimaryEmailAddr"] = {"Address": email}
    if phone:
        body["PrimaryPhone"] = {"FreeFormNumber": phone}
    if company_name:
        body["CompanyName"] = company_name
    return qb_request("customer", method="POST", body=body)


# ================================================================
# 3. INVOICES
# ================================================================

@mcp.tool()
def list_invoices(max_results: int = 20):
    """
    List recent invoices in QuickBooks.
    Returns invoice ID, customer name, amount, balance, and due date.
    max_results: Number of invoices to return (default 20).
    """
    # NOTE: ORDER BY not used — not supported reliably in sandbox
    resp = qb_query(f"SELECT * FROM Invoice MAXRESULTS {max_results}")
    return extract(resp, "Invoice")


@mcp.tool()
def get_invoice(invoice_id: str):
    """
    Get complete details of a single invoice.
    invoice_id: The QuickBooks invoice ID (find it using list_invoices).
    """
    return qb_request(f"invoice/{invoice_id}")


@mcp.tool()
def create_invoice(
    customer_id: str,
    item_name: str,
    item_description: str,
    amount: float,
    due_date: str = None,
    memo: str = None
):
    """
    Create a new invoice for a customer with a single line item.

    customer_id: REQUIRED. QB customer ID. Use list_customers to find it.
    item_name: REQUIRED. Name of the product or service (e.g. "Consulting", "Web Design").
    item_description: REQUIRED. Description shown on the invoice (e.g. "Monthly consulting services").
    amount: REQUIRED. Total amount for this line item (e.g. 500.00).
    due_date: Optional. Payment due date in YYYY-MM-DD format (e.g. "2025-06-30").
    memo: Optional. A note shown on the invoice to the customer.

    Example: Create invoice for customer ID "1", service "Consulting", 
             description "Monthly retainer", amount 1500.00, due 2025-07-01
    """
    body = {
        "CustomerRef": {"value": customer_id},
        "Line": [
            {
                "DetailType": "SalesItemLineDetail",
                "Amount": amount,
                "Description": item_description,
                "SalesItemLineDetail": {
                    "ItemRef": {"name": item_name}
                }
            }
        ]
    }
    if due_date:
        body["DueDate"] = due_date
    if memo:
        body["CustomerMemo"] = {"value": memo}
    return qb_request("invoice", method="POST", body=body)


@mcp.tool()
def send_invoice_email(invoice_id: str, email_address: str = None):
    """
    Send an invoice to the customer by email.
    invoice_id: REQUIRED. The ID of the invoice to send (find using list_invoices).
    email_address: Optional. Email to send to. If omitted, uses the customer's email on file.

    Example: Send invoice "25" to "client@example.com"
    """
    params = {}
    if email_address:
        params["sendTo"] = email_address
    # QuickBooks requires Content-Type to be octet-stream for this endpoint
    load_dotenv(override=True)
    token = os.getenv("QUICKBOOKS_ACCESS_TOKEN")
    url = f"{QB_BASE_URL}/{REALM_ID}/invoice/{invoice_id}/send"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/octet-stream"
    }
    try:
        resp = requests.post(url, headers=headers, params=params, timeout=30)
        print(f"SEND EMAIL STATUS: {resp.status_code}")
        print(f"SEND EMAIL BODY  : {resp.text[:500]}")
        if resp.status_code not in [200, 201]:
            return {"success": False, "status_code": resp.status_code, "error": resp.text}
        return resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


# ================================================================
# 4. PAYMENTS
# ================================================================

@mcp.tool()
def list_payments(max_results: int = 20):
    """
    List all received payments in QuickBooks.
    Returns payment ID, customer name, amount, and date.
    max_results: Number of payments to return (default 20).
    """
    resp = qb_query(f"SELECT * FROM Payment MAXRESULTS {max_results}")
    return extract(resp, "Payment")


@mcp.tool()
def get_payment(payment_id: str):
    """
    Get complete details of a single payment.
    payment_id: The QuickBooks payment ID (find it using list_payments).
    """
    return qb_request(f"payment/{payment_id}")


# ================================================================
# 5. BILLS
# ================================================================

@mcp.tool()
def list_outstanding_bills(max_results: int = 20):
    """
    List all outstanding (unpaid) bills — accounts payable.
    Only returns bills where the remaining balance is greater than zero.
    Also returns the total amount owed across all outstanding bills.
    max_results: Number of bills to return (default 20).
    """
    # NOTE: ORDER BY removed — not supported on all fields in QB sandbox
    resp = qb_query(
        f"SELECT * FROM Bill WHERE Balance > '0' MAXRESULTS {max_results}"
    )
    result = extract(resp, "Bill")
    if result.get("success") and result.get("data"):
        result["total_outstanding"] = round(
            sum(float(b.get("Balance", 0)) for b in result["data"]), 2
        )
    return result


@mcp.tool()
def get_bill(bill_id: str):
    """
    Get complete details of a single bill.
    bill_id: The QuickBooks bill ID (find it using list_outstanding_bills).
    """
    return qb_request(f"bill/{bill_id}")


# ================================================================
# 6. ACCOUNTS (CHART OF ACCOUNTS)
# ================================================================

@mcp.tool()
def list_accounts(account_type: str = None, max_results: int = 100):
    """
    List the chart of accounts in QuickBooks.
    Leave account_type empty to get ALL accounts.

    account_type filter options (use exact spelling):
      Bank                    — Checking, savings accounts
      Accounts Receivable     — Money owed to you by customers
      Other Current Asset     — Inventory, prepaid expenses
      Fixed Asset             — Equipment, property
      Accounts Payable        — Money you owe vendors
      Credit Card             — Credit card accounts
      Other Current Liability — Short-term liabilities
      Long Term Liability     — Loans, mortgages
      Equity                  — Owner equity, retained earnings
      Income                  — Revenue accounts
      Cost of Goods Sold      — Direct costs
      Expense                 — Operating expenses
      Other Income            — Non-operating income
      Other Expense           — Non-operating expenses

    Example: list_accounts(account_type="Bank") returns only bank accounts.
    """
    if account_type:
        query = f"SELECT * FROM Account WHERE AccountType = '{account_type}' MAXRESULTS {max_results}"
    else:
        query = f"SELECT * FROM Account MAXRESULTS {max_results}"
    resp = qb_query(query)
    return extract(resp, "Account")


# ================================================================
# 7. REPORTS
# ================================================================

@mcp.tool()
def get_profit_and_loss(start_date: str = None, end_date: str = None):
    """
    Generate a Profit & Loss (Income Statement) report.
    Shows total income, expenses, and net profit/loss for a period.

    start_date: Optional. Start of the date range in YYYY-MM-DD (e.g. "2024-01-01").
    end_date: Optional. End of the date range in YYYY-MM-DD (e.g. "2024-12-31").
    If dates are omitted, defaults to the current fiscal year.

    Example: Get P&L for full year 2024 → start_date="2024-01-01", end_date="2024-12-31"
    """
    params = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return qb_request("reports/ProfitAndLoss", params=params or None)


@mcp.tool()
def get_balance_sheet(as_of_date: str = None):
    """
    Generate a Balance Sheet report.
    Shows assets, liabilities, and equity at a specific point in time.

    as_of_date: Optional. Date in YYYY-MM-DD format (e.g. "2024-12-31").
    If omitted, defaults to today's date.

    Example: Balance sheet as of end of 2024 → as_of_date="2024-12-31"
    """
    params = {}
    if as_of_date:
        params["as_of"] = as_of_date
    return qb_request("reports/BalanceSheet", params=params or None)


@mcp.tool()
def get_ar_aging_report():
    """
    Generate an Accounts Receivable Aging report.
    Shows all customers who owe you money, broken down by how overdue each invoice is:
    current (not yet due), 1-30 days late, 31-60 days, 61-90 days, 90+ days.
    Useful for chasing overdue payments.
    """
    return qb_request("reports/AgedReceivables")


# ================================================================
# FASTAPI ENDPOINTS
# ================================================================

@app.get("/")
def home():
    return {
        "status": "QuickBooks MCP Server is running",
        "total_tools": 17,
        "capabilities": {
            "company":   ["get_company_info"],
            "customers": ["list_customers", "search_customers", "get_customer", "create_customer"],
            "invoices":  ["list_invoices", "get_invoice", "create_invoice", "send_invoice_email"],
            "payments":  ["list_payments", "get_payment"],
            "bills":     ["list_outstanding_bills", "get_bill"],
            "accounts":  ["list_accounts"],
            "reports":   ["get_profit_and_loss", "get_balance_sheet", "get_ar_aging_report"]
        }
    }


@app.get("/refresh-token")
def manual_refresh():
    try:
        token = refresh_access_token()
        return {"success": True, "message": "Token refreshed", "preview": token[:20] + "..."}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/call")
async def call_tool(request: ToolRequest):
    tool_map = {
        "get_company_info":       get_company_info,
        "list_customers":         list_customers,
        "search_customers":       search_customers,
        "get_customer":           get_customer,
        "create_customer":        create_customer,
        "list_invoices":          list_invoices,
        "get_invoice":            get_invoice,
        "create_invoice":         create_invoice,
        "send_invoice_email":     send_invoice_email,
        "list_payments":          list_payments,
        "get_payment":            get_payment,
        "list_outstanding_bills": list_outstanding_bills,
        "get_bill":               get_bill,
        "list_accounts":          list_accounts,
        "get_profit_and_loss":    get_profit_and_loss,
        "get_balance_sheet":      get_balance_sheet,
        "get_ar_aging_report":    get_ar_aging_report,
    }

    if request.name not in tool_map:
        raise HTTPException(status_code=404, detail=f"Tool '{request.name}' not found")

    try:
        fn = tool_map[request.name]
        result = fn(**request.arguments) if request.arguments else fn()
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}


# ================================================================
# SSE MOUNT
# ================================================================
app.mount("/sse", mcp.sse_app())


# ================================================================
# RUN
# ================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("mcp_server:app", host="127.0.0.1", port=8000, reload=True)