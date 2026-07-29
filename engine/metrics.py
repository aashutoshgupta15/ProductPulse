import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from backend.app.database import Event as DBEvent
from typing import Dict, Any, Optional

def load_events_df(db: Session, start_date: Optional[str] = None, end_date: Optional[str] = None) -> pd.DataFrame:
    """Loads events from DB into a Pandas DataFrame."""
    query = db.query(DBEvent)
    if start_date:
        query = query.filter(DBEvent.timestamp >= start_date)
    if end_date:
        query = query.filter(DBEvent.timestamp <= end_date)
        
    events = query.all()
    if not events:
        return pd.DataFrame(columns=[
            "id", "user_id", "event_name", "timestamp", "device", 
            "country", "session_id", "screen", "browser", "feature", 
            "plan", "revenue", "properties"
        ])
        
    data = []
    for e in events:
        data.append({
            "id": e.id,
            "user_id": e.user_id,
            "event_name": e.event_name,
            "timestamp": e.timestamp,
            "device": e.device,
            "country": e.country,
            "session_id": e.session_id,
            "screen": e.screen,
            "browser": e.browser,
            "feature": e.feature,
            "plan": e.plan,
            "revenue": e.revenue or 0.0,
            "properties": e.properties or {}
        })
        
    df = pd.DataFrame(data)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df

def calculate_active_users(df: pd.DataFrame) -> Dict[str, int]:
    """Calculates active users for different intervals: DAU, WAU, MAU."""
    if df.empty:
        return {"dau": 0, "wau": 0, "mau": 0, "stickiness": 0.0}
        
    latest_date = df["timestamp"].max()
    
    # DAU (last 24 hours / daily average)
    day_ago = latest_date - pd.Timedelta(days=1)
    dau = df[df["timestamp"] >= day_ago]["user_id"].nunique()
    
    # WAU (last 7 days)
    week_ago = latest_date - pd.Timedelta(days=7)
    wau = df[df["timestamp"] >= week_ago]["user_id"].nunique()
    
    # MAU (last 30 days)
    month_ago = latest_date - pd.Timedelta(days=30)
    mau = df[df["timestamp"] >= month_ago]["user_id"].nunique()
    
    # Stickiness = DAU / MAU
    stickiness = (dau / mau * 100) if mau > 0 else 0.0
    
    return {
        "dau": dau,
        "wau": wau,
        "mau": mau,
        "stickiness": round(stickiness, 2)
    }

def get_daily_active_users_ts(df: pd.DataFrame) -> pd.DataFrame:
    """Returns a daily time series of DAU and Stickiness (DAU/MAU)."""
    if df.empty:
        return pd.DataFrame(columns=["date", "dau", "mau", "stickiness"])
        
    df = df.copy()
    df["date"] = df["timestamp"].dt.date
    
    # Get daily unique users
    daily_users = df.groupby("date")["user_id"].nunique().reset_index(name="dau")
    
    # Compute rolling MAU (30 day)
    all_dates = pd.date_range(start=df["timestamp"].min().date(), end=df["timestamp"].max().date())
    daily_users_full = pd.DataFrame({"date": all_dates.date})
    daily_users_full = daily_users_full.merge(daily_users, on="date", how="left").fillna(0)
    
    # Calculate rolling MAU (last 30 days unique users)
    mau_list = []
    for d in daily_users_full["date"]:
        start_d = d - pd.Timedelta(days=30)
        active_in_month = df[(df["timestamp"].dt.date > start_d) & (df["timestamp"].dt.date <= d)]["user_id"].nunique()
        mau_list.append(active_in_month)
        
    daily_users_full["mau"] = mau_list
    daily_users_full["stickiness"] = (daily_users_full["dau"] / daily_users_full["mau"] * 100).fillna(0).round(2)
    
    return daily_users_full

def calculate_session_metrics(df: pd.DataFrame) -> Dict[str, float]:
    """Calculates average session length (in minutes)."""
    if df.empty or "session_id" not in df.columns:
        return {"avg_session_length_min": 0.0}
        
    # Group events by session_id and calculate min & max timestamps
    sess_df = df.dropna(subset=["session_id"])
    if sess_df.empty:
        return {"avg_session_length_min": 0.0}
        
    session_times = sess_df.groupby("session_id")["timestamp"].agg(["min", "max"])
    session_times["duration"] = (session_times["max"] - session_times["min"]).dt.total_seconds() / 60.0
    
    # Exclude single-event sessions (duration = 0) if desired, or keep them. Let's filter out sessions under 5 seconds
    active_sessions = session_times[session_times["duration"] > 0.08]
    
    avg_length = active_sessions["duration"].mean() if not active_sessions.empty else 0.0
    return {"avg_session_length_min": round(float(avg_length), 2)}

def calculate_user_growth(df: pd.DataFrame) -> Dict[str, int]:
    """Classifies users into Active, New (signup event), and Returning."""
    if df.empty:
        return {"new_users": 0, "returning_users": 0, "total_users": 0}
        
    # User's first event timestamp
    first_events = df.groupby("user_id")["timestamp"].min().reset_index()
    first_events.rename(columns={"timestamp": "first_active"}, inplace=True)
    
    latest_date = df["timestamp"].max()
    week_ago = latest_date - pd.Timedelta(days=7)
    
    # New users defined as users who started active in last 7 days
    new_users = first_events[first_events["first_active"] >= week_ago]["user_id"].nunique()
    total_users = df["user_id"].nunique()
    returning_users = total_users - new_users
    
    return {
        "new_users": new_users,
        "returning_users": returning_users,
        "total_users": total_users
    }

def calculate_feature_usage(df: pd.DataFrame) -> pd.DataFrame:
    """Calculates adoption rate and usage counts for each feature."""
    if df.empty:
        return pd.DataFrame(columns=["feature", "total_events", "unique_users", "adoption_rate"])
        
    # Features can be explicit in the column, or we can look at event_name for feature adoption
    df_features = df[df["feature"].notna() & (df["feature"] != "Home") & (df["feature"] != "")]
    if df_features.empty:
        return pd.DataFrame(columns=["feature", "total_events", "unique_users", "adoption_rate"])
        
    total_active_users = df["user_id"].nunique()
    
    usage = df_features.groupby("feature").agg(
        total_events=("id", "count"),
        unique_users=("user_id", "nunique")
    ).reset_index()
    
    usage["adoption_rate"] = (usage["unique_users"] / total_active_users * 100).round(2)
    return usage.sort_values(by="total_events", ascending=False)

def calculate_revenue_metrics(df: pd.DataFrame) -> Dict[str, float]:
    """Calculates financial metrics (Revenue, AOV, Conversion Rate)."""
    if df.empty:
        return {"total_revenue": 0.0, "average_order_value": 0.0, "conversion_rate": 0.0}
        
    total_revenue = df["revenue"].sum()
    
    purchase_events = df[df["event_name"] == "Purchase"]
    num_purchases = len(purchase_events)
    aov = (total_revenue / num_purchases) if num_purchases > 0 else 0.0
    
    unique_purchasers = purchase_events["user_id"].nunique()
    total_active_users = df["user_id"].nunique()
    conversion_rate = (unique_purchasers / total_active_users * 100) if total_active_users > 0 else 0.0
    
    return {
        "total_revenue": round(float(total_revenue), 2),
        "average_order_value": round(float(aov), 2),
        "conversion_rate": round(float(conversion_rate), 2)
    }
