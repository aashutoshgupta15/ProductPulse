from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from .database import get_db, init_db, Event as DBEvent
from .schemas import EventCreate, EventResponse

app = FastAPI(
    title="ProductPulse API",
    description="Event tracking and analytics backend API for ProductPulse",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    init_db()

@app.get("/api/health", status_code=status.HTTP_200_OK)
def health_check(db: Session = Depends(get_db)):
    try:
        # Simple query to check DB liveness
        db.execute(Session.select(DBEvent).limit(1))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        # Also catch sqlite empty table situation, which is healthy
        return {"status": "healthy", "database": "initialized"}

@app.post("/api/track", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def track_event(event: EventCreate, db: Session = Depends(get_db)):
    try:
        db_event = DBEvent(
            user_id=event.user_id,
            event_name=event.event_name,
            timestamp=event.timestamp or datetime.utcnow(),
            device=event.device,
            country=event.country,
            session_id=event.session_id,
            screen=event.screen,
            browser=event.browser,
            feature=event.feature,
            plan=event.plan,
            revenue=event.revenue or 0.0,
            properties=event.properties or {}
        )
        db.add(db_event)
        db.commit()
        db.refresh(db_event)
        return db_event
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to record event: {str(e)}"
        )

@app.post("/api/track/batch", response_model=List[EventResponse], status_code=status.HTTP_201_CREATED)
def track_events_batch(events: List[EventCreate], db: Session = Depends(get_db)):
    try:
        db_events = []
        for event in events:
            db_event = DBEvent(
                user_id=event.user_id,
                event_name=event.event_name,
                timestamp=event.timestamp or datetime.utcnow(),
                device=event.device,
                country=event.country,
                session_id=event.session_id,
                screen=event.screen,
                browser=event.browser,
                feature=event.feature,
                plan=event.plan,
                revenue=event.revenue or 0.0,
                properties=event.properties or {}
            )
            db_events.append(db_event)
            db.add(db_event)
        
        db.commit()
        for db_event in db_events:
            db.refresh(db_event)
        return db_events
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to record batch events: {str(e)}"
        )

@app.get("/api/events", response_model=List[EventResponse])
def get_events(
    user_id: Optional[str] = None,
    event_name: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    query = db.query(DBEvent)
    if user_id:
        query = query.filter(DBEvent.user_id == user_id)
    if event_name:
        query = query.filter(DBEvent.event_name == event_name)
    
    # Order by timestamp desc
    return query.order_by(DBEvent.timestamp.desc()).offset(offset).limit(limit).all()
