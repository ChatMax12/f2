from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from pydantic import BaseModel

from ..database.session import get_db
from ..models import User, RoleType
from ..services.security import get_current_user, get_current_organization
from ..ai.providers import LLMProviderFactory

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


class IntentRequest(BaseModel):
    text: str
    provider: Optional[str] = "openai"


class IntentResponse(BaseModel):
    intent: str
    parameters: Dict[str, Any]
    confidence: float
    suggested_sop: Optional[str] = None
    explanation: Optional[str] = None


class StepExplanationRequest(BaseModel):
    step_type: str
    context: Optional[Dict[str, Any]] = None


@router.post("/extract-intent", response_model=IntentResponse)
async def extract_intent(
    request: IntentRequest,
    current_user: User = Depends(get_current_user)
):
    """Extract intent from natural language input"""
    
    # Get AI provider (using mock for MVP)
    try:
        provider = LLMProviderFactory.create(request.provider)
    except ValueError:
        provider = LLMProviderFactory.create("openai")
    
    # Extract intent
    result = await provider.extract_intent(request.text)
    
    # For MVP, map intents to SOP names
    sop_mapping = {
        "refund_request": "Refund Customer",
        "account_verification": "Account Verification",
        "subscription_change": "Subscription Change"
    }
    
    return IntentResponse(
        intent=result["intent"],
        parameters=result["parameters"],
        confidence=result.get("confidence", 0.9),
        suggested_sop=sop_mapping.get(result["intent"]),
        explanation="AI has analyzed your request and identified the appropriate workflow."
    )


@router.post("/explain-step")
async def explain_step(
    request: StepExplanationRequest,
    current_user: User = Depends(get_current_user)
):
    """Get explanation for why a step is running"""
    
    provider = LLMProviderFactory.create("openai")
    explanation = await provider.explain_step(request.step_type, request.context or {})
    
    return {
        "step_type": request.step_type,
        "explanation": explanation
    }


@router.post("/handle-error")
async def handle_error(
    error: str,
    context: Optional[Dict[str, Any]] = None,
    current_user: User = Depends(get_current_user)
):
    """Get AI assistance for handling errors"""
    
    provider = LLMProviderFactory.create("openai")
    suggestion = await provider.handle_error(error, context or {})
    
    return {
        "error": error,
        "suggestion": suggestion,
        "can_retry": "temporary" in error.lower() or "unavailable" in error.lower()
    }
