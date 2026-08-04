from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from ..models import WorkflowRun, WorkflowStatus, WorkflowLog, Approval, RoleType, SOP
from ..connectors.email import EmailConnector
from ..connectors.payment import PaymentConnector
from ..connectors.crm import CRMConnector


class StepHandler:
    """Base class for step handlers"""
    
    def __init__(self, db: Session, workflow_run: WorkflowRun):
        self.db = db
        self.workflow_run = workflow_run
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError


class FindCustomerHandler(StepHandler):
    """Handler for finding customer step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        email = context.get("customer_email") or step.get("input")
        
        connector = CRMConnector()
        result = connector.execute("find_customer", {"email": email})
        
        if result["success"]:
            context["customer"] = result["customer"]
            return {
                "status": "success",
                "message": f"Found customer: {result['customer'].get('name', 'Unknown')}",
                "data": result["customer"]
            }
        else:
            return {
                "status": "failed",
                "message": "Customer not found",
                "data": {}
            }


class VerifyPaymentHandler(StepHandler):
    """Handler for verifying payment step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        customer = context.get("customer", {})
        email = customer.get("email") or context.get("customer_email")
        
        connector = PaymentConnector()
        result = connector.execute("find_payment", {"email": email})
        
        if result["success"] and result["payments"]:
            latest_payment = result["payments"][0]
            context["latest_payment"] = latest_payment
            context["refund_eligible"] = latest_payment.get("status") == "succeeded"
            
            return {
                "status": "success",
                "message": f"Found payment of ${latest_payment.get('amount', 0) / 100:.2f}",
                "data": latest_payment
            }
        else:
            return {
                "status": "failed",
                "message": "No payments found",
                "data": {}
            }


class ApprovalHandler(StepHandler):
    """Handler for approval required step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        # Create an approval request
        required_role_str = step.get("required_role", "manager")
        required_role = RoleType.MANAGER
        for role in RoleType:
            if role.value == required_role_str:
                required_role = role
                break
        
        approval_amount = context.get("latest_payment", {}).get("amount", 0)
        
        approval = Approval(
            workflow_run_id=self.workflow_run.id,
            step_index=step.get("id", 0),
            approval_type="refund_approval",
            title=f"Refund Approval - ${approval_amount / 100:.2f}",
            description=f"Refund requested for customer {context.get('customer', {}).get('email', 'Unknown')}",
            metadata={
                "amount": approval_amount,
                "customer": context.get("customer", {}),
                "payment": context.get("latest_payment", {}),
            },
            required_role=required_role,
            requested_by_id=self.workflow_run.started_by,
            status="pending"
        )
        
        self.db.add(approval)
        self.db.commit()
        self.db.refresh(approval)
        
        return {
            "status": "pending_approval",
            "message": "Approval required from manager",
            "approval_id": approval.id,
            "data": {"approval_id": approval.id}
        }


class SendEmailHandler(StepHandler):
    """Handler for sending email step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        customer = context.get("customer", {})
        payment = context.get("latest_payment", {})
        
        to_email = customer.get("email") or context.get("customer_email")
        subject = step.get("subject", "Refund Confirmation")
        body = step.get("body", f"Your refund of ${payment.get('amount', 0) / 100:.2f} has been processed.")
        
        connector = EmailConnector()
        result = connector.execute("send_email", {
            "to": to_email,
            "subject": subject,
            "body": body
        })
        
        if result["success"]:
            return {
                "status": "success",
                "message": f"Email sent to {to_email}",
                "data": result
            }
        else:
            return {
                "status": "failed",
                "message": "Failed to send email",
                "data": {}
            }


class RefundPaymentHandler(StepHandler):
    """Handler for refunding payment step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        payment = context.get("latest_payment", {})
        payment_id = payment.get("id")
        amount = step.get("amount") or payment.get("amount")
        reason = step.get("reason", "requested_by_customer")
        
        connector = PaymentConnector()
        result = connector.execute("refund_payment", {
            "payment_id": payment_id,
            "amount": amount,
            "reason": reason
        })
        
        if result["success"]:
            context["refund_id"] = result["refund_id"]
            return {
                "status": "success",
                "message": f"Refund of ${amount / 100:.2f} processed successfully",
                "data": result
            }
        else:
            return {
                "status": "failed",
                "message": "Failed to process refund",
                "data": {}
            }


class UpdateCustomerHandler(StepHandler):
    """Handler for updating customer record step"""
    
    def execute(self, step: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        customer = context.get("customer", {})
        customer_id = customer.get("id")
        updates = step.get("updates", {"last_refund_date": "now"})
        
        connector = CRMConnector()
        result = connector.execute("update_customer", {
            "customer_id": customer_id,
            "updates": updates
        })
        
        if result["success"]:
            return {
                "status": "success",
                "message": "Customer record updated",
                "data": result
            }
        else:
            return {
                "status": "failed",
                "message": "Failed to update customer record",
                "data": {}
            }


# Handler registry
HANDLER_REGISTRY = {
    "find_customer": FindCustomerHandler,
    "verify_payment": VerifyPaymentHandler,
    "approval": ApprovalHandler,
    "send_email": SendEmailHandler,
    "refund_payment": RefundPaymentHandler,
    "update_customer": UpdateCustomerHandler,
}


def get_handler(step_type: str, db: Session, workflow_run: WorkflowRun) -> Optional[StepHandler]:
    handler_class = HANDLER_REGISTRY.get(step_type)
    if handler_class:
        return handler_class(db, workflow_run)
    return None
