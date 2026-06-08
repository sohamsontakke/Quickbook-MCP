"""
QuickBooks Reports Tools
MCP tools for generating QuickBooks financial reports.
"""

import logging
from typing import Any, Optional
from fastmcp import FastMCP

logger = logging.getLogger(__name__)


def register_reports_tools(mcp: FastMCP) -> None:
    """Register all reports-related MCP tools."""

    @mcp.tool()
    def get_profit_and_loss(
        access_token: str,
        realm_id: str,
        start_date: str,
        end_date: str,
        accounting_method: str = "Accrual"
    ) -> dict[str, Any]:
        """
        Get the Profit and Loss report.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            start_date: Report start date in YYYY-MM-DD format
            end_date: Report end date in YYYY-MM-DD format
            accounting_method: 'Accrual' or 'Cash' (default: Accrual)
            
        Returns:
            dict: Profit and Loss report data
        """
        from tools.auth import _get_report

        try:
            params = {
                "start_date": start_date,
                "end_date": end_date,
                "accounting_method": accounting_method
            }
            result = _get_report(access_token, realm_id, "ProfitAndLoss", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting P&L report: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_balance_sheet(
        access_token: str,
        realm_id: str,
        as_of_date: str,
        accounting_method: str = "Accrual"
    ) -> dict[str, Any]:
        """
        Get the Balance Sheet report.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            as_of_date: Report date in YYYY-MM-DD format
            accounting_method: 'Accrual' or 'Cash' (default: Accrual)
            
        Returns:
            dict: Balance Sheet report data
        """
        from tools.auth import _get_report

        try:
            params = {
                "start_date": as_of_date,
                "end_date": as_of_date,
                "accounting_method": accounting_method
            }
            result = _get_report(access_token, realm_id, "BalanceSheet", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting Balance Sheet: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_cash_flow(
        access_token: str,
        realm_id: str,
        start_date: str,
        end_date: str
    ) -> dict[str, Any]:
        """
        Get the Cash Flow Statement report.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            start_date: Report start date in YYYY-MM-DD format
            end_date: Report end date in YYYY-MM-DD format
            
        Returns:
            dict: Cash Flow report data
        """
        from tools.auth import _get_report

        try:
            params = {
                "start_date": start_date,
                "end_date": end_date
            }
            result = _get_report(access_token, realm_id, "CashFlow", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting Cash Flow report: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_accounts_receivable_aging(
        access_token: str,
        realm_id: str,
        as_of_date: Optional[str] = None,
        aging_period: int = 30
    ) -> dict[str, Any]:
        """
        Get the Accounts Receivable Aging Summary report.
        Shows outstanding customer balances grouped by age.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            as_of_date: Report date in YYYY-MM-DD format (defaults to today)
            aging_period: Number of days per aging bucket (default: 30)
            
        Returns:
            dict: AR Aging report data
        """
        from tools.auth import _get_report

        try:
            params: dict[str, Any] = {"aging_period": aging_period}
            if as_of_date:
                params["end_date"] = as_of_date

            result = _get_report(access_token, realm_id, "AgedReceivablesSummary", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting AR Aging report: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_accounts_payable_aging(
        access_token: str,
        realm_id: str,
        as_of_date: Optional[str] = None,
        aging_period: int = 30
    ) -> dict[str, Any]:
        """
        Get the Accounts Payable Aging Summary report.
        Shows outstanding vendor balances grouped by age.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            as_of_date: Report date in YYYY-MM-DD format (defaults to today)
            aging_period: Number of days per aging bucket (default: 30)
            
        Returns:
            dict: AP Aging report data
        """
        from tools.auth import _get_report

        try:
            params: dict[str, Any] = {"aging_period": aging_period}
            if as_of_date:
                params["end_date"] = as_of_date

            result = _get_report(access_token, realm_id, "AgedPayablesSummary", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting AP Aging report: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_sales_by_customer(
        access_token: str,
        realm_id: str,
        start_date: str,
        end_date: str
    ) -> dict[str, Any]:
        """
        Get the Sales by Customer Summary report.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            start_date: Report start date in YYYY-MM-DD format
            end_date: Report end date in YYYY-MM-DD format
            
        Returns:
            dict: Sales by Customer report data
        """
        from tools.auth import _get_report

        try:
            params = {
                "start_date": start_date,
                "end_date": end_date
            }
            result = _get_report(access_token, realm_id, "CustomerSales", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting Sales by Customer report: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_general_ledger(
        access_token: str,
        realm_id: str,
        start_date: str,
        end_date: str,
        accounting_method: str = "Accrual"
    ) -> dict[str, Any]:
        """
        Get the General Ledger report.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            start_date: Report start date in YYYY-MM-DD format
            end_date: Report end date in YYYY-MM-DD format
            accounting_method: 'Accrual' or 'Cash' (default: Accrual)
            
        Returns:
            dict: General Ledger report data
        """
        from tools.auth import _get_report

        try:
            params = {
                "start_date": start_date,
                "end_date": end_date,
                "accounting_method": accounting_method
            }
            result = _get_report(access_token, realm_id, "GeneralLedger", params)
            return {
                "status": "success",
                "report": _format_report(result)
            }
        except Exception as e:
            logger.error(f"Error getting General Ledger: {str(e)}")
            return {"status": "error", "message": str(e)}


def _format_report(report_data: dict) -> dict[str, Any]:
    """Format a report response for clean output."""
    header = report_data.get("Header", {})
    columns = report_data.get("Columns", {}).get("Column", [])
    rows = report_data.get("Rows", {}).get("Row", [])

    return {
        "report_name": header.get("ReportName"),
        "report_basis": header.get("ReportBasis"),
        "start_period": header.get("StartPeriod"),
        "end_period": header.get("EndPeriod"),
        "currency": header.get("Currency"),
        "time_generated": header.get("Time"),
        "columns": [col.get("ColTitle", "") for col in columns],
        "rows": _parse_rows(rows)
    }


def _parse_rows(rows: list) -> list[dict]:
    """Recursively parse report rows."""
    parsed = []
    for row in rows:
        row_type = row.get("type", "")
        row_data: dict[str, Any] = {"type": row_type}

        # Get row header/label
        header = row.get("Header", {})
        if header:
            col_data = header.get("ColData", [])
            row_data["label"] = col_data[0].get("value", "") if col_data else ""

        # Get row values
        row_values = row.get("ColData", [])
        if row_values:
            row_data["label"] = row_values[0].get("value", "")
            row_data["values"] = [col.get("value", "") for col in row_values[1:]]

        # Get summary row
        summary = row.get("Summary", {})
        if summary:
            summary_data = summary.get("ColData", [])
            row_data["summary"] = {
                "label": summary_data[0].get("value", "") if summary_data else "",
                "values": [col.get("value", "") for col in summary_data[1:]] if summary_data else []
            }

        # Recursively parse nested rows
        nested_rows = row.get("Rows", {}).get("Row", [])
        if nested_rows:
            row_data["rows"] = _parse_rows(nested_rows)

        parsed.append(row_data)

    return parsed
