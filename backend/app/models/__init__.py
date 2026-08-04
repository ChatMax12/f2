from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, JSON, Enum as SQLEnum, Float, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from ..database.base import Base


class RoleType(enum.Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    AGENT = "agent"


class WorkflowStatus(enum.Enum):
    CREATED = "created"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    PAUSED = "paused"
    FAILED = "failed"
    COMPLETED = "completed"


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    users = relationship("User", back_populates="organization")
    sops = relationship("SOP", back_populates="organization")
    integrations = relationship("Integration", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    role = Column(SQLEnum(RoleType), default=RoleType.AGENT)
    organization_id = Column(Integer, ForeignKey("organizations.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    organization = relationship("Organization", back_populates="users")
    workflow_runs = relationship("WorkflowRun", back_populates="started_by_user")
    approvals_requested = relationship("Approval", foreign_keys="Approval.requested_by_id", back_populates="requested_by")
    approvals_resolved = relationship("Approval", foreign_keys="Approval.resolved_by_id", back_populates="resolved_by")


class SOP(Base):
    __tablename__ = "sops"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text)
    trigger = Column(String, default="manual")  # manual, automatic, webhook
    workflow_definition = Column(JSON, nullable=False)
    organization_id = Column(Integer, ForeignKey("organizations.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"))

    organization = relationship("Organization", back_populates="sops")
    creator = relationship("User")
    workflow_runs = relationship("WorkflowRun", back_populates="sop")


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    sop_id = Column(Integer, ForeignKey("sops.id"))
    status = Column(SQLEnum(WorkflowStatus), default=WorkflowStatus.CREATED)
    current_step_index = Column(Integer, default=0)
    context = Column(JSON, default=dict)
    started_by = Column(Integer, ForeignKey("users.id"))
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    error_message = Column(Text)

    sop = relationship("SOP", back_populates="workflow_runs")
    started_by_user = relationship("User", back_populates="workflow_runs")
    logs = relationship("WorkflowLog", back_populates="workflow_run", order_by="WorkflowLog.timestamp")
    approvals = relationship("Approval", back_populates="workflow_run")


class WorkflowLog(Base):
    __tablename__ = "workflow_logs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"))
    step_index = Column(Integer)
    step_type = Column(String)
    action = Column(String)
    status = Column(String)  # success, failed, pending
    message = Column(Text)
    data = Column(JSON)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    workflow_run = relationship("WorkflowRun", back_populates="logs")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"))
    step_index = Column(Integer)
    approval_type = Column(String)
    title = Column(String)
    description = Column(Text)
    metadata = Column(JSON)
    required_role = Column(SQLEnum(RoleType), default=RoleType.MANAGER)
    requested_by_id = Column(Integer, ForeignKey("users.id"))
    resolved_by_id = Column(Integer, ForeignKey("users.id"))
    status = Column(String, default="pending")  # pending, approved, rejected
    resolution_notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True))

    workflow_run = relationship("WorkflowRun", back_populates="approvals")
    requested_by = relationship("User", foreign_keys=[requested_by_id], back_populates="approvals_requested")
    resolved_by = relationship("User", foreign_keys=[resolved_by_id], back_populates="approvals_resolved")


class Integration(Base):
    __tablename__ = "integrations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"))
    provider = Column(String, nullable=False)  # gmail, stripe, slack, hubspot
    name = Column(String)
    credentials = Column(JSON)  # Encrypted in production
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    organization = relationship("Organization", back_populates="integrations")


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"))
    email = Column(String, index=True)
    name = Column(String)
    external_id = Column(String)
    metadata = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    organization = relationship("Organization")


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"))
    subject = Column(String)
    status = Column(String, default="open")
    priority = Column(String, default="medium")
    metadata = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    organization = relationship("Organization")
    customer = relationship("Customer")
