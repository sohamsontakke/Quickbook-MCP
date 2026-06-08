"""
QuickBooks Invoice Tools
MCP tools for managing QuickBooks invoices.
"""

import logging
from typing import Any, Optional
from fastmcp import FastMCP

logger = logging.getLogger(__name__)


def register_invoice_tools(mcp: FastMCP) -> None:
    """Register all invoice-related MCP tools."""

    @mcp.tool()
    def list_invoices(
        access_token: str,
        realm_id: str,
        max_results: int = 100,
        start_position: int = 1,
        customer_id: Optional[str] = None,
        status: Optional[str] = None
    ) -> dict[str, Any]:
        """
        List invoices from QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            max_results: Maximum number of results (default: 100, max: 1000)
            start_position: Starting position for pagination (default: 1)
            customer_id: Filter by customer ID (optional)
            status: Filter by status - 'Paid', 'Unpaid', 'Overdue' (optional)
            
        Returns:
            dict: List of invoices
        """
        from tools.auth import run_query

        try:
            conditions = []
            if customer_id:
                conditions.append(f"CustomerRef = '{customer_id}'")

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            query = (
                f"SELECT * FROM Invoice {where_clause} "
                f"STARTPOSITION {start_position} MAXRESULTS {max_results}"
            )

            result = run_query(access_token, realm_id, query)
            invoices = result.get("QueryResponse", {}).get("Invoice", [])

            # Filter by status if requested (client-side filtering)
            if status:
                invoices = _filter_by_status(invoices, status)

            return {
                "status": "success",
                "count": len(invoices),
                "start_position": start_position,
                "invoices": [_format_invoice(inv) for inv in invoices]
            }
        except Exception as e:
            logger.error(f"Error listing invoices: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_invoice(
        access_token: str,
        realm_id: str,
        invoice_id: str
    ) -> dict[str, Any]:
        """
        Get a specific invoice by ID.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            invoice_id: The QuickBooks invoice ID
            
        Returns:
            dict: Invoice details including line items
        """
        from tools.auth import make_api_request

        try:
            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="invoice",
                method="GET",
                entity_id=invoice_id
            )

            invoice = result.get("Invoice", {})
            return {
                "status": "success",
                "invoice": _format_invoice(invoice)
            }
        except Exception as e:
            logger.error(f"Error getting invoice {invoice_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def create_invoice(
        access_token: str,
        realm_id: str,
        customer_id: str,
        line_items: list[dict[str, Any]],
        due_date: Optional[str] = None,
        invoice_date: Optional[str] = None,
        memo: Optional[str] = None,
        email_status: Optional[str] = None,
        billing_email: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Create a new invoice in QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            customer_id: The customer ID to bill
            line_items: List of line items. Each item should have:
                - description (str): Item description
                - amount (float): Line item amount
                - quantity (float, optional): Quantity (default: 1)
                - unit_price (float, optional): Unit price
                - item_id (str, optional): QuickBooks item/product ID
                - detail_type (str, optional): 'SalesItemLineDetail' or 'DescriptionOnly' (default: SalesItemLineDetail)
            due_date: Due date in YYYY-MM-DD format (optional)
            invoice_date: Invoice date in YYYY-MM-DD format (optional, defaults to today)
            memo: Customer-visible memo/message on the invoice
            email_status: 'NotSet', 'NeedToSend', or 'EmailSent'
            billing_email: Email address to send invoice to
            
        Returns:
            dict: Created invoice details
        """
        from tools.auth import make_api_request

        try:
            # Build line items
            formatted_lines = []
            for item in line_items:
                detail_type = item.get("detail_type", "SalesItemLineDetail")
                line: dict[str, Any] = {
                    "DetailType": detail_type,
                    "Amount": item.get("amount", 0),
                    "Description": item.get("description", "")
                }

                if detail_type == "SalesItemLineDetail":
                    sales_detail: dict[str, Any] = {}
                    if item.get("item_id"):
                        sales_detail["ItemRef"] = {"value": item["item_id"]}
                    if item.get("quantity"):
                        sales_detail["Qty"] = item["quantity"]
                    if item.get("unit_price"):
                        sales_detail["UnitPrice"] = item["unit_price"]
                    line["SalesItemLineDetail"] = sales_detail
                elif detail_type == "DescriptionOnly":
                    line["DescriptionLineDetail"] = {}

                formatted_lines.append(line)

            invoice_data: dict[str, Any] = {
                "CustomerRef": {"value": customer_id},
                "Line": formatted_lines
            }

            if due_date:
                invoice_data["DueDate"] = due_date
            if invoice_date:
                invoice_data["TxnDate"] = invoice_date
            if memo:
                invoice_data["CustomerMemo"] = {"value": memo}
            if email_status:
                invoice_data["EmailStatus"] = email_status
            if billing_email:
                invoice_data["BillEmail"] = {"Address": billing_email}

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="invoice",
                method="POST",
                payload=invoice_data
            )

            invoice = result.get("Invoice", {})
            return {
                "status": "success",
                "message": f"Invoice created successfully",
                "invoice": _format_invoice(invoice)
            }
        except Exception as e:
            logger.error(f"Error creating invoice: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def update_invoice(
        access_token: str,
        realm_id: str,
        invoice_id: str,
        sync_token: str,
        due_date: Optional[str] = None,
        memo: Optional[str] = None,
        email_status: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Update an existing invoice (sparse update).
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            invoice_id: The QuickBooks invoice ID
            sync_token: Current SyncToken (get from get_invoice first)
            due_date: New due date in YYYY-MM-DD format
            memo: Updated customer memo
            email_status: Updated email status
            
        Returns:
            dict: Updated invoice details
        """
        from tools.auth import make_api_request

        try:
            update_data: dict[str, Any] = {
                "Id": invoice_id,
                "SyncToken": sync_token,
                "sparse": True
            }

            if due_date is not None:
                update_data["DueDate"] = due_date
            if memo is not None:
                update_data["CustomerMemo"] = {"value": memo}
            if email_status is not None:
                update_data["EmailStatus"] = email_status

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="invoice",
                method="POST",
                payload=update_data
            )

            invoice = result.get("Invoice", {})
            return {
                "status": "success",
                "message": f"Invoice {invoice_id} updated successfully",
                "invoice": _format_invoice(invoice)
            }
        except Exception as e:
            logger.error(f"Error updating invoice {invoice_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def void_invoice(
        access_token: str,
        realm_id: str,
        invoice_id: str,
        sync_token: str
    ) -> dict[str, Any]:
        """
        Void an invoice (sets all amounts to zero, keeps the record).
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            invoice_id: The QuickBooks invoice ID
            sync_token: Current SyncToken (get from get_invoice first)
            
        Returns:
            dict: Voided invoice details
        """
        from tools.auth import make_api_request

        try:
            void_data = {
                "Id": invoice_id,
                "SyncToken": sync_token,
                "sparse": True
            }

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="invoice",
                method="POST",
                payload=void_data,
                params={"operation": "void"}
            )

            invoice = result.get("Invoice", {})
            return {
                "status": "success",
                "message": f"Invoice {invoice_id} voided successfully",
                "invoice": _format_invoice(invoice)
            }
        except Exception as e:
            logger.error(f"Error voiding invoice {invoice_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def send_invoice(
        access_token: str,
        realm_id: str,
        invoice_id: str,
        send_to_email: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Send an invoice via email.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            invoice_id: The QuickBooks invoice ID
            send_to_email: Email address to send to (uses customer email if not provided)
            
        Returns:
            dict: Result of the send operation
        """
        from tools.auth import _get_base_url
        import requests

        try:
            base_url = _get_base_url()
            url = f"{base_url}/{realm_id}/invoice/{invoice_id}/send"

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/octet-stream"
            }

            params: dict[str, str] = {"minorversion": "65"}
            if send_to_email:
                params["sendTo"] = send_to_email

            response = requests.post(url, headers=headers, params=params, timeout=30)

            if response.status_code not in (200, 201):
                raise Exception(f"Send failed: {response.status_code} - {response.text}")

            return {
                "status": "success",
                "message": f"Invoice {invoice_id} sent successfully",
                "data": response.json()
            }
        except Exception as e:
            logger.error(f"Error sending invoice {invoice_id}: {str(e)}")
            return {"status": "error", "message": str(e)}


def _filter_by_status(invoices: list, status: str) -> list:
    """Filter invoices by payment status."""
    from datetime import date

    today = date.today().isoformat()
    filtered = []

    for inv in invoices:
        balance = float(inv.get("Balance", 0))
        due_date = inv.get("DueDate", "")

        if status.lower() == "paid" and balance == 0:
            filtered.append(inv)
        elif status.lower() == "unpaid" and balance > 0:
            filtered.append(inv)
        elif status.lower() == "overdue" and balance > 0 and due_date < today:
            filtered.append(inv)

    return filtered


def _format_invoice(invoice: dict) -> dict[str, Any]:
    """Format an invoice object for clean output."""
    lines = []
    for line in invoice.get("Line", []):
        if line.get("DetailType") in ("SalesItemLineDetail", "DescriptionOnly"):
            detail = line.get("SalesItemLineDetail", {})
            lines.append({
                "id": line.get("Id"),
                "description": line.get("Description"),
                "amount": line.get("Amount"),
                "quantity": detail.get("Qty"),
                "unit_price": detail.get("UnitPrice"),
                "item_id": detail.get("ItemRef", {}).get("value"),
                "item_name": detail.get("ItemRef", {}).get("name")
            })

    return {
        "id": invoice.get("Id"),
        "sync_token": invoice.get("SyncToken"),
        "doc_number": invoice.get("DocNumber"),
        "customer_id": invoice.get("CustomerRef", {}).get("value"),
        "customer_name": invoice.get("CustomerRef", {}).get("name"),
        "invoice_date": invoice.get("TxnDate"),
        "due_date": invoice.get("DueDate"),
        "total_amount": invoice.get("TotalAmt"),
        "balance": invoice.get("Balance"),
        "status": "Paid" if float(invoice.get("Balance", 0)) == 0 else "Unpaid",
        "email_status": invoice.get("EmailStatus"),
        "billing_email": invoice.get("BillEmail", {}).get("Address"),
        "memo": invoice.get("CustomerMemo", {}).get("value"),
        "line_items": lines,
        "created_at": invoice.get("MetaData", {}).get("CreateTime"),
        "updated_at": invoice.get("MetaData", {}).get("LastUpdatedTime")
    }
