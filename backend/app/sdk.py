import requests
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List

logger = logging.getLogger("ProductPulseSDK")

class ProductPulseSDK:
    def __init__(self, api_url: str = "http://localhost:8000"):
        self.api_url = api_url.rstrip("/")
        self.queue: List[Dict[str, Any]] = []

    def track(
        self,
        user_id: str,
        event_name: str,
        device: Optional[str] = None,
        country: Optional[str] = None,
        session_id: Optional[str] = None,
        screen: Optional[str] = None,
        browser: Optional[str] = None,
        feature: Optional[str] = None,
        plan: Optional[str] = None,
        revenue: Optional[float] = 0.0,
        properties: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ) -> bool:
        """Tracks a single event by sending a POST request to the API."""
        payload = {
            "user_id": user_id,
            "event_name": event_name,
            "timestamp": (timestamp or datetime.utcnow()).isoformat(),
            "device": device,
            "country": country,
            "session_id": session_id,
            "screen": screen,
            "browser": browser,
            "feature": feature,
            "plan": plan,
            "revenue": revenue,
            "properties": properties or {}
        }
        
        try:
            response = requests.post(f"{self.api_url}/api/track", json=payload, timeout=5)
            if response.status_code == 201:
                return True
            else:
                logger.error(f"Failed to track event. Status code: {response.status_code}, Response: {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error connecting to ProductPulse API: {str(e)}")
            return False

    def enqueue(
        self,
        user_id: str,
        event_name: str,
        device: Optional[str] = None,
        country: Optional[str] = None,
        session_id: Optional[str] = None,
        screen: Optional[str] = None,
        browser: Optional[str] = None,
        feature: Optional[str] = None,
        plan: Optional[str] = None,
        revenue: Optional[float] = 0.0,
        properties: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ):
        """Queues an event in memory to be sent in a batch later."""
        event = {
            "user_id": user_id,
            "event_name": event_name,
            "timestamp": (timestamp or datetime.utcnow()).isoformat(),
            "device": device,
            "country": country,
            "session_id": session_id,
            "screen": screen,
            "browser": browser,
            "feature": feature,
            "plan": plan,
            "revenue": revenue,
            "properties": properties or {}
        }
        self.queue.append(event)

    def flush(self) -> bool:
        """Sends all queued events in a batch request."""
        if not self.queue:
            return True
            
        try:
            response = requests.post(f"{self.api_url}/api/track/batch", json=self.queue, timeout=10)
            if response.status_code == 201:
                self.queue = []
                return True
            else:
                logger.error(f"Failed to flush event queue. Status code: {response.status_code}, Response: {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error connecting to ProductPulse API to flush: {str(e)}")
            return False
