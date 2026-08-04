from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from pydantic import BaseModel

from ..database.session import get_db
from ..models import WorkflowRun, WorkflowStatus, User, Approval, RoleType
from ..services.security import get_current_user, get_current_organization
from ..workflow_engine import WorkflowEngine

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])


class WorkflowRunRequest(BaseModel):
    sop_id: int
    initial_context: Optional[Dict[str, Any]] = None


class WorkflowRunResponse(BaseModel):
    id: int
    sop_id: int
    status: str
    current_step_index: int
    started_at: str
    
    class Config:
        from_attributes = True


class ApprovalRequest(BaseModel):
    approved: bool
    notes: Optional[str] = None


@router.post("/run", response_model=WorkflowRunResponse)
async def run_workflow(
    request: WorkflowRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # All roles can execute SOPs
    engine = WorkflowEngine(db)
    
    # Load SOP
    sop = engine.load_workflow(request.sop_id)
    if not sop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOP not found"
        )
    
    # Check if SOP belongs to user's organization
    if sop.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this SOP"
        )
    
    if not sop.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This SOP is no longer active"
        )
    
    # Create and start workflow run
    workflow_run = engine.create_run(
        sop=sop,
        started_by=current_user.id,
        initial_context=request.initial_context or {}
    )
    
    # Execute first step
    result = engine.execute_step(workflow_run, 0)
    
    return WorkflowRunResponse(
        id=workflow_run.id,
        sop_id=workflow_run.sop_id,
        status=workflow_run.status.value,
        current_step_index=workflow_run.current_step_index,
        started_at=workflow_run.started_at.isoformat() if workflow_run.started_at else None
    )


@router.get("/{run_id}")
async def get_workflow_status(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    workflow_run = db.query(WorkflowRun).filter(WorkflowRun.id == run_id).first()
    
    if not workflow_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow run not found"
        )
    
    # Check if user has access
    if workflow_run.sop.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    engine = WorkflowEngine(db)
    return engine.get_workflow_status(run_id)


@router.get("/")
async def list_workflow_runs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization),
    status_filter: Optional[str] = None,
    limit: int = 50
):
    query = db.query(WorkflowRun).join(WorkflowRun.sop).filter(
        SOP.organization_id == organization_id
    )
    
    if status_filter:
        try:
            status_enum = WorkflowStatus(status_filter)
            query = query.filter(WorkflowRun.status == status_enum)
        except ValueError:
            pass
    
    runs = query.order_by(WorkflowRun.started_at.desc()).limit(limit).all()
    
    return [
        {
            "id": run.id,
            "sop_id": run.sop_id,
            "sop_name": run.sop.name,
            "status": run.status.value,
            "current_step_index": run.current_step_index,
            "started_by": run.started_by,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None
        }
        for run in runs
    ]


# Import SOP here to avoid circular dependency
from ..models import SOP
