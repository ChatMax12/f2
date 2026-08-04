from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from ..database.session import get_db
from ..models import User, RoleType
from ..services.security import get_current_user, get_current_organization

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats")
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    from ..models import WorkflowRun, WorkflowStatus, SOP, Approval
    
    # Count workflows by status
    total_workflows = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id
    ).count()
    
    active_workflows = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id,
        WorkflowRun.status.in_([WorkflowStatus.RUNNING, WorkflowStatus.WAITING_APPROVAL])
    ).count()
    
    completed_workflows = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id,
        WorkflowRun.status == WorkflowStatus.COMPLETED
    ).count()
    
    failed_workflows = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id,
        WorkflowRun.status == WorkflowStatus.FAILED
    ).count()
    
    pending_approvals = db.query(Approval).join(Approval.workflow_run).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id,
        Approval.status == "pending"
    ).count()
    
    total_sops = db.query(SOP).filter(
        SOP.organization_id == organization_id,
        SOP.is_active == True
    ).count()
    
    return {
        "total_workflows": total_workflows,
        "active_workflows": active_workflows,
        "completed_workflows": completed_workflows,
        "failed_workflows": failed_workflows,
        "pending_approvals": pending_approvals,
        "total_sops": total_sops
    }


@router.get("/recent-workflows")
async def get_recent_workflows(
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    from ..models import WorkflowRun, SOP
    
    runs = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id
    ).order_by(WorkflowRun.started_at.desc()).limit(limit).all()
    
    return [
        {
            "id": run.id,
            "sop_name": run.sop.name,
            "status": run.status.value,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "started_by_email": run.started_by_user.email if run.started_by_user else None
        }
        for run in runs
    ]


@router.get("/pending-approvals")
async def get_pending_approvals_summary(
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    from ..models import Approval, WorkflowRun, SOP
    
    approvals = db.query(Approval).join(Approval.workflow_run).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id,
        Approval.status == "pending"
    ).order_by(Approval.created_at.desc()).limit(limit).all()
    
    return [
        {
            "id": approval.id,
            "title": approval.title,
            "description": approval.description,
            "workflow_run_id": approval.workflow_run_id,
            "required_role": approval.required_role.value,
            "created_at": approval.created_at.isoformat() if approval.created_at else None,
            "requested_by_email": approval.requested_by.email if approval.requested_by else None
        }
        for approval in approvals
    ]
