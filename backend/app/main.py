from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database.session import get_db, engine
from .database.base import Base
from .models import User, Organization, RoleType, SOP
from .services.auth import get_password_hash

# Import routers
from .api.auth import router as auth_router
from .api.sops import router as sops_router
from .api.workflows import router as workflows_router
from .api.approvals import router as approvals_router
from .api.ai_assistant import router as ai_router
from .api.dashboard import router as dashboard_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="SupportFlow AI",
        description="Customer Support SOP Execution Platform",
        version="1.0.0"
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Create database tables
    Base.metadata.create_all(bind=engine)
    
    # Include routers
    app.include_router(auth_router)
    app.include_router(sops_router)
    app.include_router(workflows_router)
    app.include_router(approvals_router)
    app.include_router(ai_router)
    app.include_router(dashboard_router)
    
    @app.get("/")
    async def root():
        return {
            "name": "SupportFlow AI",
            "version": "1.0.0",
            "description": "Customer Support SOP Execution Platform"
        }
    
    @app.get("/health")
    async def health_check(db: Session = Depends(get_db)):
        try:
            db.execute("SELECT 1")
            return {"status": "healthy"}
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}
    
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
