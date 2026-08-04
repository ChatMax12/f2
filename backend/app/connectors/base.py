from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseConnector(ABC):
    """Base class for all integration connectors"""
    
    def __init__(self, credentials: Optional[Dict[str, Any]] = None):
        self.credentials = credentials or {}
    
    @abstractmethod
    def execute(self, action: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute an action with given parameters"""
        pass
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider name"""
        pass


class ConnectorRegistry:
    """Registry for managing connector instances"""
    
    _connectors: Dict[str, BaseConnector] = {}
    
    @classmethod
    def register(cls, name: str, connector: BaseConnector):
        cls._connectors[name] = connector
    
    @classmethod
    def get(cls, name: str) -> Optional[BaseConnector]:
        return cls._connectors.get(name)
    
    @classmethod
    def list_connectors(cls) -> list:
        return list(cls._connectors.keys())
