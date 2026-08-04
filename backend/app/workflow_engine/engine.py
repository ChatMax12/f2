from typing import Any, Dict, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from ..models import WorkflowRun, WorkflowStatus, WorkflowLog, SOP
from .handlers import get_handler


class WorkflowEngine:
    """Core workflow execution engine"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def load_workflow(self, sop_id: int) -> Optional[SOP]:
        """Load SOP by ID"""
        return self.db.query(SOP).filter(SOP.id == sop_id).first()
    
    def create_run(self, sop: SOP, started_by: int, initial_context: Dict[str, Any] = None) -> WorkflowRun:
        """Create a new workflow run"""
        workflow_run = WorkflowRun(
            sop_id=sop.id,
            status=WorkflowStatus.CREATED,
            current_step_index=0,
            context=initial_context or {},
            started_by=started_by
        )
        self.db.add(workflow_run)
        self.db.commit()
        self.db.refresh(workflow_run)
        
        # Log creation
        self._log_step(
            workflow_run,
            0,
            "system",
            "workflow_started",
            "success",
            f"Workflow '{sop.name}' started"
        )
        
        return workflow_run
    
    def execute_step(self, workflow_run: WorkflowRun, step_index: int) -> Dict[str, Any]:
        """Execute a single step in the workflow"""
        sop = self.db.query(SOP).filter(SOP.id == workflow_run.sop_id).first()
        if not sop:
            return {"status": "error", "message": "SOP not found"}
        
        steps = sop.workflow_definition.get("steps", [])
        if step_index >= len(steps):
            # All steps completed
            self._complete_workflow(workflow_run)
            return {"status": "completed", "message": "All steps completed"}
        
        step = steps[step_index]
        step_type = step.get("type")
        
        # Update workflow status to running
        workflow_run.status = WorkflowStatus.RUNNING
        workflow_run.current_step_index = step_index
        self.db.commit()
        
        # Get handler for this step type
        handler = get_handler(step_type, self.db, workflow_run)
        if not handler:
            error_msg = f"No handler found for step type: {step_type}"
            self._log_step(
                workflow_run,
                step_index,
                step_type,
                step_type,
                "failed",
                error_msg
            )
            return {"status": "error", "message": error_msg}
        
        try:
            # Execute the step
            result = handler.execute(step, workflow_run.context)
            
            # Log the result
            self._log_step(
                workflow_run,
                step_index,
                step_type,
                step_type,
                result["status"],
                result["message"],
                result.get("data", {})
            )
            
            # Handle different result statuses
            if result["status"] == "pending_approval":
                workflow_run.status = WorkflowStatus.WAITING_APPROVAL
                self.db.commit()
                return {
                    "status": "waiting_approval",
                    "message": result["message"],
                    "approval_id": result.get("approval_id")
                }
            elif result["status"] == "failed":
                workflow_run.status = WorkflowStatus.FAILED
                workflow_run.error_message = result["message"]
                self.db.commit()
                return {"status": "failed", "message": result["message"]}
            else:
                # Success - move to next step
                return {"status": "success", "message": result["message"], "next_step": step_index + 1}
                
        except Exception as e:
            error_msg = str(e)
            self._log_step(
                workflow_run,
                step_index,
                step_type,
                step_type,
                "failed",
                f"Error: {error_msg}"
            )
            workflow_run.status = WorkflowStatus.FAILED
            workflow_run.error_message = error_msg
            self.db.commit()
            return {"status": "error", "message": error_msg}
    
    def resume_workflow(self, workflow_run: WorkflowRun) -> Dict[str, Any]:
        """Resume a paused workflow after approval"""
        if workflow_run.status != WorkflowStatus.WAITING_APPROVAL:
            return {"status": "error", "message": "Workflow is not waiting for approval"}
        
        # Check if all pending approvals are resolved
        pending_approvals = self.db.query(Approval).filter(
            Approval.workflow_run_id == workflow_run.id,
            Approval.status == "pending"
        ).all()
        
        if pending_approvals:
            return {"status": "error", "message": "Still waiting for approvals"}
        
        # Move to next step
        next_step = workflow_run.current_step_index + 1
        return self.execute_step(workflow_run, next_step)
    
    def _complete_workflow(self, workflow_run: WorkflowRun):
        """Mark workflow as completed"""
        workflow_run.status = WorkflowStatus.COMPLETED
        workflow_run.completed_at = datetime.utcnow()
        self.db.commit()
        
        self._log_step(
            workflow_run,
            -1,
            "system",
            "workflow_completed",
            "success",
            "Workflow completed successfully"
        )
    
    def _log_step(
        self,
        workflow_run: WorkflowRun,
        step_index: int,
        step_type: str,
        action: str,
        status: str,
        message: str,
        data: Dict[str, Any] = None
    ):
        """Create a workflow log entry"""
        log = WorkflowLog(
            workflow_run_id=workflow_run.id,
            step_index=step_index,
            step_type=step_type,
            action=action,
            status=status,
            message=message,
            data=data or {}
        )
        self.db.add(log)
        self.db.commit()
    
    def get_workflow_status(self, workflow_run_id: int) -> Dict[str, Any]:
        """Get detailed status of a workflow run"""
        workflow_run = self.db.query(WorkflowRun).filter(
            WorkflowRun.id == workflow_run_id
        ).first()
        
        if not workflow_run:
            return {"error": "Workflow run not found"}
        
        logs = self.db.query(WorkflowLog).filter(
            WorkflowLog.workflow_run_id == workflow_run_id
        ).order_by(WorkflowLog.timestamp).all()
        
        approvals = self.db.query(Approval).filter(
            Approval.workflow_run_id == workflow_run_id
        ).all()
        
        return {
            "id": workflow_run.id,
            "sop_id": workflow_run.sop_id,
            "status": workflow_run.status.value,
            "current_step_index": workflow_run.current_step_index,
            "context": workflow_run.context,
            "started_at": workflow_run.started_at.isoformat() if workflow_run.started_at else None,
            "completed_at": workflow_run.completed_at.isoformat() if workflow_run.completed_at else None,
            "error_message": workflow_run.error_message,
            "logs": [
                {
                    "id": log.id,
                    "step_index": log.step_index,
                    "step_type": log.step_type,
                    "action": log.action,
                    "status": log.status,
                    "message": log.message,
                    "timestamp": log.timestamp.isoformat() if log.timestamp else None
                }
                for log in logs
            ],
            "approvals": [
                {
                    "id": approval.id,
                    "title": approval.title,
                    "status": approval.status,
                    "required_role": approval.required_role.value,
                    "created_at": approval.created_at.isoformat() if approval.created_at else None
                }
                for approval in approvals
            ]
        }


# Import Approval here to avoid circular dependency
from ..models import Approval
