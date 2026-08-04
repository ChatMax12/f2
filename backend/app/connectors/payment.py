from typing import Any, Dict
from .base import BaseConnector


class PaymentConnector(BaseConnector):
    """Mock Stripe connector for payment operations"""
    
    @property
    def provider_name(self) -> str:
        return "stripe"
    
    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action == "find_payment":
            return self.find_payment(
                customer_id=parameters.get("customer_id"),
                email=parameters.get("email"),
            )
        elif action == "refund_payment":
            return self.refund_payment(
                payment_id=parameters.get("payment_id"),
                amount=parameters.get("amount"),
                reason=parameters.get("reason"),
            )
        elif action == "get_payment_details":
            return self.get_payment_details(
                payment_id=parameters.get("payment_id"),
            )
        else:
            raise ValueError(f"Unknown action: {action}")
    
    def find_payment(
        self,
        customer_id: str = None,
        email: str = None,
    ) -> Dict[str, Any]:
        # Mock implementation - in production this would call Stripe API
        return {
            "success": True,
            "payments": [
                {
                    "id": "mock_pay_123",
                    "amount": 9900,
                    "currency": "usd",
                    "status": "succeeded",
                    "created": "2024-01-15T10:30:00Z",
                    "customer_email": email or "customer@example.com",
                }
            ],
            "count": 1,
            "mock": True,
        }
    
    def refund_payment(
        self,
        payment_id: str,
        amount: int = None,
        reason: str = "requested_by_customer",
    ) -> Dict[str, Any]:
        # Mock implementation
        return {
            "success": True,
            "refund_id": f"mock_ref_{id(payment_id)}",
            "payment_id": payment_id,
            "amount": amount,
            "status": "succeeded",
            "reason": reason,
            "mock": True,
        }
    
    def get_payment_details(
        self,
        payment_id: str,
    ) -> Dict[str, Any]:
        # Mock implementation
        return {
            "success": True,
            "payment": {
                "id": payment_id,
                "amount": 9900,
                "currency": "usd",
                "status": "succeeded",
                "customer_email": "customer@example.com",
            },
            "mock": True,
        }
