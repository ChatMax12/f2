from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from ..database.session import get_db
from ..models import Approval, User, RoleType
from ..services.security import get_current_user, get_current_organization

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


class ApprovalResponse(BaseModel):
    id: int
    workflow_run_id: int
    step_index: int
    approval_type: str
    title: str
    description: str
    metadata: dict
    required_role: str
    status: str
    requested_by_id: int
    created_at: str
    
    class Config:
        from_attributes = True


@router.get("/pending", response_model=List[ApprovalResponse])
async def get_pending_approvals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    # Get all pending approvals for the organization
    approvals = db.query(Approval).join(Approval.workflow_run).join(WorkflowRun.sop).filter(
        Approval.status == "pending",
        SOP.organization_id == organization_id
    ).order_by(Approval.created_at.desc()).all()
    
    return approvals


@router.post("/{approval_id}/decide")
async def decide_approval(
    approval_id: int,
    approved: bool,
    notes: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    approval = db.query(Approval).filter(Approval.id == approval_id).first()
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found"
        )
    
    # Check if user has permission to approve
    if current_user.role not in [RoleType.ADMIN, RoleType.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers and admins can approve requests"
        )
    
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This approval has already been resolved"
        )
    
    # Update approval
    approval.status = "approved" if approved else "rejected"
    approval.resolved_by_id = current_user.id
    approval.resolution_notes = notes
    db.commit()
    db.refresh(approval)
    
    # If approved, resume the workflow
    if approved:
        from ..workflow_engine import WorkflowEngine
        engine = WorkflowEngine(db)
        workflow_run = approval.workflow_run
        result = engine.resume_workflow(workflow_run)
        
        return {
            "message": f"Approval {'approved' if approved else 'rejected'}",
            "approval_id": approval_id,
            "workflow_status": result.get("status"),
            "notes": notes
        }
    
    return {
        "message": f"Approval {'approved' if approved else 'rejected'}",
        "approval_id": approval_id,
        "notes": notes
    }


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval(
    approval_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    approval = db.query(Approval).filter(Approval.id == approval_id).first()
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found"
        )
    
    # Verify access
    workflow_run = approval.workflow_run
    if workflow_run.sop.organization_id != organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return approval


# Import WorkflowRun here to avoid circular dependency
from ..models import WorkflowRun
