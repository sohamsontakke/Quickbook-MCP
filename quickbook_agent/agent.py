import json
import httpx
from google.adk.agents import Agent
from google.adk.tools import FunctionTool

# ---------------------------------------------------
# Config
# ---------------------------------------------------
MCP_CALL_URL = "http://127.0.0.1:8000/call"


# ---------------------------------------------------
# Generic MCP Tool Caller
# ---------------------------------------------------
async def call_mcp_tool(tool_name: str, tool_args: dict = None):
    """
    Calls your QuickBooks MCP server /call endpoint
    """
    if tool_args is None:
        tool_args = {}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            MCP_CALL_URL,
            json={
                "name": tool_name,
                "arguments": tool_args
            }
        )

        response.raise_for_status()
        return response.json()


# ---------------------------------------------------
# Tool Wrappers
# ---------------------------------------------------

async def get_company_info():
    return await call_mcp_tool("get_company_info")


async def list_invoices():
    return await call_mcp_tool("list_invoices")


async def get_profit_loss():
    return await call_mcp_tool("profit_and_loss_report")


async def list_customers():
    return await call_mcp_tool("list_customers")


# ---------------------------------------------------
# ADK Tools
# ---------------------------------------------------
company_tool = FunctionTool(get_company_info)
invoice_tool = FunctionTool(list_invoices)
profit_tool = FunctionTool(get_profit_loss)
customers_tool = FunctionTool(list_customers)


# ---------------------------------------------------
# ROOT AGENT (required by ADK)
# ---------------------------------------------------
root_agent = Agent(
    name="quickbooks_agent",
    model="gemini-2.0-flash",
    description="QuickBooks assistant for invoices, customers, and financial reports",
    instruction="""
You are a QuickBooks assistant.

Help users:
- Get company info
- List invoices
- Find unpaid invoices
- List customers
- Get profit/loss reports

Always use tools when financial/accounting data is needed.
Provide concise business-friendly responses.
""",
    tools=[
        company_tool,
        invoice_tool,
        profit_tool,
        customers_tool
    ]
)