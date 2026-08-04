from typing import Any, Dict, Optional
from .base import BaseConnector


class EmailConnector(BaseConnector):
    """Mock Gmail connector for sending emails"""
    
    @property
    def provider_name(self) -> str:
        return "gmail"
    
    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action == "send_email":
            return self.send_email(
                to=parameters.get("to"),
                subject=parameters.get("subject"),
                body=parameters.get("body"),
                cc=parameters.get("cc"),
            )
        elif action == "find_email":
            return self.find_email(
                query=parameters.get("query"),
                limit=parameters.get("limit", 10),
            )
        else:
            raise ValueError(f"Unknown action: {action}")
    
    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        cc: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Mock implementation - in production this would call Gmail API
        return {
            "success": True,
            "message_id": f"mock_msg_{id(to)}_{id(subject)}",
            "status": "sent",
            "to": to,
            "subject": subject,
            "mock": True,
        }
    
    def find_email(
        self,
        query: str,
        limit: int = 10,
    ) -> Dict[str, Any]:
        # Mock implementation
        return {
            "success": True,
            "emails": [],
            "count": 0,
            "mock": True,
        }
