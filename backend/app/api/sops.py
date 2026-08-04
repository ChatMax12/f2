from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from ..database.session import get_db
from ..models import SOP, User, WorkflowStatus
from ..services.security import get_current_user, get_current_organization, require_role, RoleType

router = APIRouter(prefix="/api/sops", tags=["SOPs"])


class SOPCreate(BaseModel):
    name: str
    description: Optional[str] = None
    trigger: str = "manual"
    workflow_definition: dict


class SOPUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    trigger: Optional[str] = None
    workflow_definition: Optional[dict] = None
    is_active: Optional[bool] = None


class SOPResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    trigger: str
    workflow_definition: dict
    is_active: bool
    organization_id: int
    created_by: Optional[int]
    
    class Config:
        from_attributes = True


@router.post("/", response_model=SOPResponse)
async def create_sop(
    sop_data: SOPCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Only admins and managers can create SOPs
    if current_user.role not in [RoleType.ADMIN, RoleType.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins and managers can create SOPs"
        )
    
    sop = SOP(
        name=sop_data.name,
        description=sop_data.description,
        trigger=sop_data.trigger,
        workflow_definition=sop_data.workflow_definition,
        organization_id=current_user.organization_id,
        created_by=current_user.id,
        is_active=True
    )
    db.add(sop)
    db.commit()
    db.refresh(sop)
    
    return sop


@router.get("/", response_model=List[SOPResponse])
async def list_sops(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization),
    include_inactive: bool = False
):
    query = db.query(SOP).filter(SOP.organization_id == organization_id)
    
    if not include_inactive:
        query = query.filter(SOP.is_active == True)
    
    return query.order_by(SOP.created_at.desc()).all()


@router.get("/{sop_id}", response_model=SOPResponse)
async def get_sop(
    sop_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    sop = db.query(SOP).filter(
        SOP.id == sop_id,
        SOP.organization_id == organization_id
    ).first()
    
    if not sop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOP not found"
        )
    
    return sop


@router.put("/{sop_id}", response_model=SOPResponse)
async def update_sop(
    sop_id: int,
    sop_data: SOPUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    # Only admins can update SOPs
    if current_user.role != RoleType.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can update SOPs"
        )
    
    sop = db.query(SOP).filter(
        SOP.id == sop_id,
        SOP.organization_id == organization_id
    ).first()
    
    if not sop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOP not found"
        )
    
    # Update fields
    if sop_data.name is not None:
        sop.name = sop_data.name
    if sop_data.description is not None:
        sop.description = sop_data.description
    if sop_data.trigger is not None:
        sop.trigger = sop_data.trigger
    if sop_data.workflow_definition is not None:
        sop.workflow_definition = sop_data.workflow_definition
    if sop_data.is_active is not None:
        sop.is_active = sop_data.is_active
    
    db.commit()
    db.refresh(sop)
    
    return sop


@router.delete("/{sop_id}")
async def delete_sop(
    sop_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    organization_id: int = Depends(get_current_organization)
):
    # Only admins can delete SOPs
    if current_user.role != RoleType.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can delete SOPs"
        )
    
    sop = db.query(SOP).filter(
        SOP.id == sop_id,
        SOP.organization_id == organization_id
    ).first()
    
    if not sop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="SOP not found"
        )
    
    # Soft delete by setting is_active to False
    sop.is_active = False
    db.commit()
    
    return {"message": "SOP deleted successfully"}
