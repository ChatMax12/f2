from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
    
    @abstractmethod
    async def extract_intent(self, text: str) -> Dict[str, Any]:
        """Extract intent and parameters from natural language input"""
        pass
    
    @abstractmethod
    async def explain_step(self, step_type: str, context: Dict[str, Any]) -> str:
        """Explain why a step is running"""
        pass
    
    @abstractmethod
    async def handle_error(self, error: str, context: Dict[str, Any]) -> str:
        """Provide explanation and suggestions for errors"""
        pass
    
    @abstractmethod
    async def summarize(self, text: str, max_length: int = 100) -> str:
        """Summarize text"""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI GPT provider implementation"""
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self._client = None
    
    def _get_client(self):
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("openai package not installed")
        return self._client
    
    async def extract_intent(self, text: str) -> Dict[str, Any]:
        # Mock implementation for MVP - in production would call OpenAI API
        return {
            "intent": "refund_request",
            "parameters": {
                "customer": "extracted_customer",
                "action": "refund",
                "order": "latest"
            },
            "confidence": 0.95,
            "mock": True
        }
    
    async def explain_step(self, step_type: str, context: Dict[str, Any]) -> str:
        explanations = {
            "find_customer": "Looking up the customer record to verify their identity and account status.",
            "verify_payment": "Checking payment history because refund eligibility requires verification of the transaction.",
            "approval": "This step requires manager approval due to company policy for refunds above threshold.",
            "send_email": "Sending confirmation email to keep the customer informed about the action taken.",
            "refund_payment": "Processing the actual refund through the payment processor.",
        }
        return explanations.get(step_type, f"Executing {step_type} step as part of the workflow.")
    
    async def handle_error(self, error: str, context: Dict[str, Any]) -> str:
        if "API" in error.upper() or "UNAVAILABLE" in error.upper():
            return f"The external service returned an error: {error}. This may be temporary. Consider retrying or contacting the administrator if the issue persists."
        elif "NOT FOUND" in error.upper():
            return f"The requested resource was not found: {error}. Please verify the input parameters and try again."
        else:
            return f"An error occurred during execution: {error}. Review the logs for more details."
    
    async def summarize(self, text: str, max_length: int = 100) -> str:
        # Simple truncation for MVP
        if len(text) <= max_length:
            return text
        return text[:max_length-3] + "..."


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider implementation"""
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self._client = None
    
    def _get_client(self):
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.AsyncClient(api_key=self.api_key)
            except ImportError:
                raise ImportError("anthropic package not installed")
        return self._client
    
    async def extract_intent(self, text: str) -> Dict[str, Any]:
        # Mock implementation for MVP
        return {
            "intent": "refund_request",
            "parameters": {
                "customer": "extracted_customer",
                "action": "refund",
                "order": "latest"
            },
            "confidence": 0.95,
            "mock": True
        }
    
    async def explain_step(self, step_type: str, context: Dict[str, Any]) -> str:
        explanations = {
            "find_customer": "Looking up the customer record to verify their identity and account status.",
            "verify_payment": "Checking payment history because refund eligibility requires verification of the transaction.",
            "approval": "This step requires manager approval due to company policy for refunds above threshold.",
            "send_email": "Sending confirmation email to keep the customer informed about the action taken.",
            "refund_payment": "Processing the actual refund through the payment processor.",
        }
        return explanations.get(step_type, f"Executing {step_type} step as part of the workflow.")
    
    async def handle_error(self, error: str, context: Dict[str, Any]) -> str:
        if "API" in error.upper() or "UNAVAILABLE" in error.upper():
            return f"The external service returned an error: {error}. This may be temporary. Consider retrying or contacting the administrator if the issue persists."
        elif "NOT FOUND" in error.upper():
            return f"The requested resource was not found: {error}. Please verify the input parameters and try again."
        else:
            return f"An error occurred during execution: {error}. Review the logs for more details."
    
    async def summarize(self, text: str, max_length: int = 100) -> str:
        if len(text) <= max_length:
            return text
        return text[:max_length-3] + "..."


class LLMProviderFactory:
    """Factory for creating LLM provider instances"""
    
    _providers: Dict[str, type] = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
    }
    
    @classmethod
    def create(cls, provider_name: str, api_key: Optional[str] = None) -> LLMProvider:
        provider_class = cls._providers.get(provider_name.lower())
        if not provider_class:
            raise ValueError(f"Unknown LLM provider: {provider_name}")
        return provider_class(api_key=api_key)
    
    @classmethod
    def list_providers(cls) -> List[str]:
        return list(cls._providers.keys())
