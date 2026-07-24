from fastapi import APIRouter

from agrisense_api.api.routes.agent import conversation_router
from agrisense_api.api.routes.agent import router as agent_router
from agrisense_api.api.routes.auth import router as auth_router
from agrisense_api.api.routes.conversations import router as conversations_router
from agrisense_api.api.routes.location import router as location_router
from agrisense_api.api.routes.weather import router as weather_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(agent_router)
api_router.include_router(conversations_router)
api_router.include_router(conversation_router)
api_router.include_router(location_router)
api_router.include_router(weather_router)
