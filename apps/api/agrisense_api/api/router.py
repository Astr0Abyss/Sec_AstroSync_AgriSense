from fastapi import APIRouter

from agrisense_api.api.routes.agent import router as agent_router

api_router = APIRouter()
api_router.include_router(agent_router)
