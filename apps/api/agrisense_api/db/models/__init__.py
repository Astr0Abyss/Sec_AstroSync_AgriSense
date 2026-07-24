"""Application ORM models.

Importing this package registers every application table on ``Base.metadata``.
LangGraph's checkpointer owns its own tables and is intentionally not modeled
here.
"""

from agrisense_api.db.models.crop_data import (
    CropCalendarEntry,
    CropCost,
    CropFinancialBaseline,
    CropMaster,
    CropRequirement,
    CropSource,
    CropValidationIssue,
    ExpectedYield,
    FertilizerScheduleEntry,
    IrrigationScheduleEntry,
    MarketPriceAssumption,
)
from agrisense_api.db.models.entities import (
    AgentRun,
    AgentStep,
    Conversation,
    ConversationSummary,
    CropRecommendation,
    Farm,
    FarmProfile,
    FinancialProjection,
    MemoryFact,
    Message,
    PaymentTransaction,
    PendingConfirmation,
    RagChunk,
    RagDocument,
    SeasonActivity,
    SeasonPlan,
    User,
    UserSession,
    WeatherSnapshot,
)

__all__ = [
    "AgentRun",
    "AgentStep",
    "Conversation",
    "ConversationSummary",
    "CropRecommendation",
    "CropCalendarEntry",
    "CropCost",
    "CropFinancialBaseline",
    "CropMaster",
    "CropRequirement",
    "CropSource",
    "CropValidationIssue",
    "ExpectedYield",
    "Farm",
    "FarmProfile",
    "FinancialProjection",
    "FertilizerScheduleEntry",
    "IrrigationScheduleEntry",
    "MarketPriceAssumption",
    "MemoryFact",
    "Message",
    "PaymentTransaction",
    "PendingConfirmation",
    "RagChunk",
    "RagDocument",
    "SeasonActivity",
    "SeasonPlan",
    "User",
    "UserSession",
    "WeatherSnapshot",
]
