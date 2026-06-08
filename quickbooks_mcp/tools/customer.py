"""
QuickBooks Customer Tools
MCP tools for managing QuickBooks customers.
"""

import logging
from typing import Any, Optional
from fastmcp import FastMCP

logger = logging.getLogger(__name__)


def register_customer_tools(mcp: FastMCP) -> None:
    """Register all customer-related MCP tools."""

    @mcp.tool()
    def list_customers(
        access_token: str,
        realm_id: str,
        max_results: int = 100,
        start_position: int = 1,
        active_only: bool = True
    ) -> dict[str, Any]:
        """
        List all customers in QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            max_results: Maximum number of results to return (default: 100, max: 1000)
            start_position: Starting position for pagination (default: 1)
            active_only: If True, only return active customers (default: True)
            
        Returns:
            dict: List of customers with their details
        """
        from tools.auth import run_query

        try:
            active_filter = "WHERE Active = true" if active_only else ""
            query = (
                f"SELECT * FROM Customer {active_filter} "
                f"STARTPOSITION {start_position} MAXRESULTS {max_results}"
            )

            result = run_query(access_token, realm_id, query)
            customers = result.get("QueryResponse", {}).get("Customer", [])

            return {
                "status": "success",
                "count": len(customers),
                "start_position": start_position,
                "customers": [_format_customer(c) for c in customers]
            }
        except Exception as e:
            logger.error(f"Error listing customers: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_customer(
        access_token: str,
        realm_id: str,
        customer_id: str
    ) -> dict[str, Any]:
        """
        Get a specific customer by ID.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            customer_id: The QuickBooks customer ID
            
        Returns:
            dict: Customer details
        """
        from tools.auth import make_api_request

        try:
            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="customer",
                method="GET",
                entity_id=customer_id
            )

            customer = result.get("Customer", {})
            return {
                "status": "success",
                "customer": _format_customer(customer)
            }
        except Exception as e:
            logger.error(f"Error getting customer {customer_id}: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def search_customers(
        access_token: str,
        realm_id: str,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Search for customers by name, email, or phone.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            display_name: Customer display name to search for (partial match)
            email: Customer email address
            phone: Customer phone number
            
        Returns:
            dict: Matching customers
        """
        from tools.auth import run_query

        try:
            conditions = []
            if display_name:
                conditions.append(f"DisplayName LIKE '%{display_name}%'")
            if email:
                conditions.append(f"PrimaryEmailAddr = '{email}'")
            if phone:
                conditions.append(f"PrimaryPhone = '{phone}'")

            where_clause = " AND ".join(conditions) if conditions else "Active = true"
            query = f"SELECT * FROM Customer WHERE {where_clause} MAXRESULTS 50"

            result = run_query(access_token, realm_id, query)
            customers = result.get("QueryResponse", {}).get("Customer", [])

            return {
                "status": "success",
                "count": len(customers),
                "customers": [_format_customer(c) for c in customers]
            }
        except Exception as e:
            logger.error(f"Error searching customers: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def create_customer(
        access_token: str,
        realm_id: str,
        display_name: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        company_name: Optional[str] = None,
        billing_line1: Optional[str] = None,
        billing_city: Optional[str] = None,
        billing_state: Optional[str] = None,
        billing_zip: Optional[str] = None,
        billing_country: Optional[str] = None,
        notes: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Create a new customer in QuickBooks.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            display_name: Customer display name (required, must be unique)
            first_name: Customer first name
            last_name: Customer last name
            email: Customer email address
            phone: Customer phone number
            company_name: Company name
            billing_line1: Billing address line 1
            billing_city: Billing city
            billing_state: Billing state/province
            billing_zip: Billing ZIP/postal code
            billing_country: Billing country
            notes: Additional notes about the customer
            
        Returns:
            dict: Created customer details
        """
        from tools.auth import make_api_request

        try:
            customer_data: dict[str, Any] = {
                "DisplayName": display_name
            }

            if first_name:
                customer_data["GivenName"] = first_name
            if last_name:
                customer_data["FamilyName"] = last_name
            if company_name:
                customer_data["CompanyName"] = company_name
            if email:
                customer_data["PrimaryEmailAddr"] = {"Address": email}
            if phone:
                customer_data["PrimaryPhone"] = {"FreeFormNumber": phone}
            if notes:
                customer_data["Notes"] = notes

            # Build billing address if any address field is provided
            if any([billing_line1, billing_city, billing_state, billing_zip, billing_country]):
                billing_addr: dict[str, str] = {}
                if billing_line1:
                    billing_addr["Line1"] = billing_line1
                if billing_city:
                    billing_addr["City"] = billing_city
                if billing_state:
                    billing_addr["CountrySubDivisionCode"] = billing_state
                if billing_zip:
                    billing_addr["PostalCode"] = billing_zip
                if billing_country:
                    billing_addr["Country"] = billing_country
                customer_data["BillAddr"] = billing_addr

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="customer",
                method="POST",
                payload=customer_data
            )

            customer = result.get("Customer", {})
            return {
                "status": "success",
                "message": f"Customer '{display_name}' created successfully",
                "customer": _format_customer(customer)
            }
        except Exception as e:
            logger.error(f"Error creating customer: {str(e)}")
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def update_customer(
        access_token: str,
        realm_id: str,
        customer_id: str,
        sync_token: str,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        active: Optional[bool] = None,
        notes: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Update an existing customer. Requires the current SyncToken for optimistic locking.
        
        Args:
            access_token: Valid OAuth2 access token
            realm_id: QuickBooks company/realm ID
            customer_id: The QuickBooks customer ID
            sync_token: Current SyncToken (get from get_customer first)
            display_name: New display name
            email: New email address
            phone: New phone number
            active: Set to False to deactivate the customer
            notes: Updated notes
            
        Returns:
            dict: Updated customer details
        """
        from tools.auth import make_api_request

        try:
            # Build sparse update payload
            update_data: dict[str, Any] = {
                "Id": customer_id,
                "SyncToken": sync_token,
                "sparse": True
            }

            if display_name is not None:
                update_data["DisplayName"] = display_name
            if email is not None:
                update_data["PrimaryEmailAddr"] = {"Address": email}
            if phone is not None:
                update_data["PrimaryPhone"] = {"FreeFormNumber": phone}
            if active is not None:
                update_data["Active"] = active
            if notes is not None:
                update_data["Notes"] = notes

            result = make_api_request(
                access_token=access_token,
                realm_id=realm_id,
                endpoint="customer",
                method="POST",
                payload=update_data
            )

            customer = result.get("Customer", {})
            return {
                "status": "success",
                "message": f"Customer {customer_id} updated successfully",
                "customer": _format_customer(customer)
            }
        except Exception as e:
            logger.error(f"Error updating customer {customer_id}: {str(e)}")
            return {"status": "error", "message": str(e)}


def _format_customer(customer: dict) -> dict[str, Any]:
    """Format a customer object for clean output."""
    bill_addr = customer.get("BillAddr", {})
    return {
        "id": customer.get("Id"),
        "sync_token": customer.get("SyncToken"),
        "display_name": customer.get("DisplayName"),
        "first_name": customer.get("GivenName"),
        "last_name": customer.get("FamilyName"),
        "company_name": customer.get("CompanyName"),
        "email": customer.get("PrimaryEmailAddr", {}).get("Address"),
        "phone": customer.get("PrimaryPhone", {}).get("FreeFormNumber"),
        "active": customer.get("Active", True),
        "balance": customer.get("Balance", 0),
        "billing_address": {
            "line1": bill_addr.get("Line1"),
            "city": bill_addr.get("City"),
            "state": bill_addr.get("CountrySubDivisionCode"),
            "zip": bill_addr.get("PostalCode"),
            "country": bill_addr.get("Country")
        } if bill_addr else None,
        "notes": customer.get("Notes"),
        "created_at": customer.get("MetaData", {}).get("CreateTime"),
        "updated_at": customer.get("MetaData", {}).get("LastUpdatedTime")
    }
