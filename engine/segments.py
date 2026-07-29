import pandas as pd
from sqlalchemy.orm import Session
from .metrics import load_events_df
from .churn import prepare_churn_features, predict_user_churn_risk

def segment_customers(db: Session) -> pd.DataFrame:
    """Classifies users into mutually exclusive high-value segments based on behavior rules."""
    df = load_events_df(db)
    if df.empty:
        return pd.DataFrame(columns=["user_id", "primary_segment", "recency_days", "frequency_sessions", "monetary_value"])
        
    # Get user features
    features_df = prepare_churn_features(df)
    
    # Get churn risk predictions (to identify Churn Risk segment)
    try:
        churn_df = predict_user_churn_risk(db)
        churn_map = dict(zip(churn_df["user_id"], churn_df["churn_probability"]))
    except Exception:
        churn_map = {uid: 0.0 for uid in features_df["user_id"]}
        
    features_df["churn_prob"] = features_df["user_id"].map(churn_map).fillna(0.0)
    
    # Determine the revenue threshold for "Whales" (top 10% of revenue contributors)
    paying_users = features_df[features_df["revenue_sum"] > 0]
    whale_threshold = paying_users["revenue_sum"].quantile(0.9) if not paying_users.empty else float('inf')
    
    segments = []
    for _, row in features_df.iterrows():
        uid = row["user_id"]
        inactive = row["inactive_days"]
        sessions = row["session_count"]
        purchases = row["total_purchases"]
        revenue = row["revenue_sum"]
        features = row["feature_usage_count"]
        premium = row["is_premium"]
        churn_prob = row["churn_prob"]
        
        # Rule sequence for segment classification (ordered from highest priority/specificity)
        if revenue > 0 and revenue >= whale_threshold:
            seg = "Whales"
        elif churn_prob >= 70.0:
            seg = "Churn Risk"
        elif inactive >= 14.0:
            seg = "Dormant Users"
        elif sessions >= 10 and features >= 15 and premium == 1:
            seg = "Power Users"
        elif inactive <= 7.0 and (sessions >= 5 or features >= 8):
            seg = "Loyal Users"
        elif inactive <= 7.0 and sessions <= 2:
            seg = "New Users"
        else:
            seg = "Standard Active"
            
        segments.append(seg)
        
    features_df["primary_segment"] = segments
    
    # Calculate counts and proportions
    output_cols = [
        "user_id", 
        "primary_segment", 
        "inactive_days", 
        "session_count", 
        "revenue_sum", 
        "feature_usage_count",
        "churn_prob"
    ]
    
    # Rename for readability
    result = features_df[output_cols].rename(columns={
        "inactive_days": "recency_days",
        "session_count": "frequency_sessions",
        "revenue_sum": "monetary_value"
    })
    
    return result

def get_segment_summary(segmented_df: pd.DataFrame) -> pd.DataFrame:
    """Calculates counts and percentages of users in each customer segment."""
    if segmented_df.empty:
        return pd.DataFrame(columns=["segment", "count", "percentage"])
        
    total_users = len(segmented_df)
    summary = segmented_df.groupby("primary_segment").agg(
        count=("user_id", "count"),
        avg_sessions=("frequency_sessions", "mean"),
        avg_revenue=("monetary_value", "mean"),
        avg_churn_prob=("churn_prob", "mean")
    ).reset_index()
    
    summary["percentage"] = (summary["count"] / total_users * 100).round(2)
    summary["avg_sessions"] = summary["avg_sessions"].round(1)
    summary["avg_revenue"] = summary["avg_revenue"].round(2)
    summary["avg_churn_prob"] = summary["avg_churn_prob"].round(1)
    
    summary.rename(columns={"primary_segment": "segment"}, inplace=True)
    return summary.sort_values(by="count", ascending=False)
