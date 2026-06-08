"""
QuickBooks Payment Tools
MCP tools for managing QuickBooks payments.
"""

import logging
from typing import Any, Optional
from fastmcp import FastMCP

logger = logging.getLogger(__name__)


def register_payment_tools(mcp: FastMCP) -> None:
    """Register all payment-related MCP tools."""

    @mcp.tool()
    def list_payments(
        access_token: str,
        realm_id: str,
        max_results: int = 100,
        start_position: int = 1,
        customer_id: Optional[str] = None
    ) -> dict[str, Any]:
        """
        List payments from QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            max_results: Maximum number of results (default: 100, max: 1000)
            start_position: Starting position for pagination (default: 1)
            customer_id: Filter by customer ID (optional)
            
        Returns:
            dict: List of payments
        """
        from tools.auth import run_query

        try:
            conditions = []
            if customer_id:
                conditions.append(f"CustomerRef = '{customer_id}'")

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            query = (
                f"SELECT * FROM Payment {where_clause} "
                f"STARTPOSITION {start_position} MAXRESULTS {max_results}"
            )

            result = run_query(access_token, realm_id, query)
            payments = result.get("QueryResponse", {}).get("Payment", [])

            return {
                "status": "success",
                "count": len(payments),
                "start_position": start_position,
                "payments": [_format_payment(p) for p in payments]
            }
        except Exception as e:
            logger.error(f"Error listing payments: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_payment(
        access_token: str,
        realm_id: str,
        payment_id: str
    ) -> dict[str, Any]:
        """
        Get a specific payment by ID.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            payment_id: The QuickBooks payment ID
            
        Returns:
            dict: Payment details
        """
        from tools.auth import make_api_request

        try:
            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="payment",
                method="GET",
                entity_id=payment_id
            )

            payment = result.get("Payment", {})
            return {
                "status": "success",
                "payment": _format_payment(payment)
            }
        except Exception as e:
            logger.error(f"Error getting payment {payment_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def create_payment(
        access_token: str,
        realm_id: str,
        customer_id: str,
        total_amount: float,
        payment_date: Optional[str] = None,
        payment_method_id: Optional[str] = None,
        deposit_account_id: Optional[str] = None,
        memo: Optional[str] = None,
        invoice_id: Optional[str] = None,
        invoice_amount: Optional[float] = None
    ) -> dict[str, Any]:
        """
        Record a payment in QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            customer_id: The customer making the payment
            total_amount: Total payment amount
            payment_date: Payment date in YYYY-MM-DD format (defaults to today)
            payment_method_id: QuickBooks payment method ID (e.g., cash, check, credit card)
            deposit_account_id: Account to deposit payment into
            memo: Internal memo/note about the payment
            invoice_id: Invoice ID to apply payment to (optional)
            invoice_amount: Amount to apply to the invoice (required if invoice_id is provided)
            
        Returns:
            dict: Created payment details
        """
        from tools.auth import make_api_request

        try:
            payment_data: dict[str, Any] = {
                "CustomerRef": {"value": customer_id},
                "TotalAmt": total_amount
            }

            if payment_date:
                payment_data["TxnDate"] = payment_date
            if payment_method_id:
                payment_data["PaymentMethodRef"] = {"value": payment_method_id}
            if deposit_account_id:
                payment_data["DepositToAccountRef"] = {"value": deposit_account_id}
            if memo:
                payment_data["PrivateNote"] = memo

            # Link payment to a specific invoice
            if invoice_id and invoice_amount is not None:
                payment_data["Line"] = [
                    {
                        "Amount": invoice_amount,
                        "LinkedTxn": [
                            {
                                "TxnId": invoice_id,
                                "TxnType": "Invoice"
                            }
                        ]
                    }
                ]

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="payment",
                method="POST",
                payload=payment_data
            )

            payment = result.get("Payment", {})
            return {
                "status": "success",
                "message": "Payment recorded successfully",
                "payment": _format_payment(payment)
            }
        except Exception as e:
            logger.error(f"Error creating payment: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def void_payment(
        access_token: str,
        realm_id: str,
        payment_id: str,
        sync_token: str
    ) -> dict[str, Any]:
        """
        Void a payment in QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            payment_id: The QuickBooks payment ID
            sync_token: Current SyncToken (get from get_payment first)
            
        Returns:
            dict: Voided payment details
        """
        from tools.auth import make_api_request

        try:
            void_data = {
                "Id": payment_id,
                "SyncToken": sync_token,
                "sparse": True
            }

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="payment",
                method="POST",
                payload=void_data,
                params={"operation": "void"}
            )

            payment = result.get("Payment", {})
            return {
                "status": "success",
                "message": f"Payment {payment_id} voided successfully",
                "payment": _format_payment(payment)
            }
        except Exception as e:
            logger.error(f"Error voiding payment {payment_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def list_payment_methods(
        access_token: str,
        realm_id: str
    ) -> dict[str, Any]:
        """
        List available payment methods in QuickBooks.
        Useful for getting payment_method_id values for create_payment.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            
        Returns:
            dict: List of payment methods
        """
        from tools.auth import run_query

        try:
            query = "SELECT * FROM PaymentMethod WHERE Active = true MAXRESULTS 100"
            result = run_query(access_token, realm_id, query)
            methods = result.get("QueryResponse", {}).get("PaymentMethod", [])

            return {
                "status": "success",
                "count": len(methods),
                "payment_methods": [
                    {
                        "id": m.get("Id"),
                        "name": m.get("Name"),
                        "type": m.get("Type"),
                        "active": m.get("Active")
                    }
                    for m in methods
                ]
            }
        except Exception as e:
            logger.error(f"Error listing payment methods: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_customer_balance(
        access_token: str,
        realm_id: str,
        customer_id: str
    ) -> dict[str, Any]:
        """
        Get the outstanding balance for a specific customer.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            customer_id: The QuickBooks customer ID
            
        Returns:
            dict: Customer balance information
        """
        from tools.auth import run_query

        try:
            # Get unpaid invoices for the customer
            query = (
                f"SELECT Id, DocNumber, DueDate, TotalAmt, Balance "
                f"FROM Invoice WHERE CustomerRef = '{customer_id}' "
                f"AND Balance > '0' MAXRESULTS 100"
            )

            result = run_query(access_token, realm_id, query)
            invoices = result.get("QueryResponse", {}).get("Invoice", [])

            total_balance = sum(float(inv.get("Balance", 0)) for inv in invoices)

            return {
                "status": "success",
                "customer_id": customer_id,
                "total_outstanding_balance": total_balance,
                "unpaid_invoice_count": len(invoices),
                "unpaid_invoices": [
                    {
                        "id": inv.get("Id"),
                        "doc_number": inv.get("DocNumber"),
                        "due_date": inv.get("DueDate"),
                        "total": inv.get("TotalAmt"),
                        "balance": inv.get("Balance")
                    }
                    for inv in invoices
                ]
            }
        except Exception as e:
            logger.error(f"Error getting customer balance: {str(e)}")
            return {"status": "error", "message": str(e)}


def _format_payment(payment: dict) -> dict[str, Any]:
    """Format a payment object for clean output."""
    linked_txns = []
    for line in payment.get("Line", []):
        for txn in line.get("LinkedTxn", []):
            linked_txns.append({
                "transaction_id": txn.get("TxnId"),
                "transaction_type": txn.get("TxnType"),
                "amount": line.get("Amount")
            })

    return {
        "id": payment.get("Id"),
        "sync_token": payment.get("SyncToken"),
        "customer_id": payment.get("CustomerRef", {}).get("value"),
        "customer_name": payment.get("CustomerRef", {}).get("name"),
        "payment_date": payment.get("TxnDate"),
        "total_amount": payment.get("TotalAmt"),
        "unapplied_amount": payment.get("UnappliedAmt"),
        "payment_method": payment.get("PaymentMethodRef", {}).get("name"),
        "deposit_account": payment.get("DepositToAccountRef", {}).get("name"),
        "memo": payment.get("PrivateNote"),
        "linked_transactions": linked_txns,
        "created_at": payment.get("MetaData", {}).get("CreateTime"),
        "updated_at": payment.get("MetaData", {}).get("LastUpdatedTime")
    }
