from pydantic import BaseModel, Field
from datetime import datetime
from typing import Dict, Any, Optional, List

class EventCreate(BaseModel):
    user_id: str = Field(..., description="Unique ID of the user performing the action")
    event_name: str = Field(..., description="Name of the event (e.g. signup, purchase)")
    timestamp: Optional[datetime] = Field(default_factory=datetime.utcnow, description="Time event occurred")
    device: Optional[str] = Field(None, description="Device used (e.g. iOS, Android, Desktop)")
    country: Optional[str] = Field(None, description="Country of the user")
    session_id: Optional[str] = Field(None, description="Unique session identifier")
    screen: Optional[str] = Field(None, description="Name of the screen or page")
    browser: Optional[str] = Field(None, description="Web browser used (e.g. Chrome, Safari)")
    feature: Optional[str] = Field(None, description="Feature associated with the event")
    plan: Optional[str] = Field(None, description="Subscription plan of user (e.g. Free, Pro, Enterprise)")
    revenue: Optional[float] = Field(0.0, description="Any revenue associated with the event")
    properties: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Custom properties")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "user_12345",
                "event_name": "Purchase",
                "timestamp": "2026-07-29T18:00:00Z",
                "device": "Desktop",
                "country": "US",
                "session_id": "sess_abc123",
                "screen": "Checkout Page",
                "browser": "Chrome",
                "feature": "Checkout",
                "plan": "Pro",
                "revenue": 49.99,
                "properties": {
                    "cart_items": 3,
                    "discount_applied": True
                }
            }
        }

class EventResponse(EventCreate):
    id: int

    class Config:
        from_attributes = True

class MetricSummary(BaseModel):
    dau: int
    wau: int
    mau: int
    stickiness: float
    avg_session_length: float
    total_revenue: float
    conversion_rate: float
