import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session
from typing import Dict, Any, Tuple, List
from .metrics import load_events_df

def prepare_churn_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Processes historical events into a tabular user feature dataset for ML.
    
    Returns:
        features_df: DataFrame of features for each user.
        training_df: Subset of features_df with labeled training instances.
    """
    if df.empty:
        cols = ["user_id", "inactive_days", "session_count", "session_duration_avg", 
                "total_purchases", "feature_usage_count", "support_tickets", 
                "is_premium", "is_android", "revenue_sum", "churned"]
        return pd.DataFrame(columns=cols), pd.DataFrame(columns=cols)
        
    latest_time = df["timestamp"].max()
    
    # 1. Calculate Recency: Inactive Days
    last_active = df.groupby("user_id")["timestamp"].max().reset_index()
    last_active["inactive_days"] = (latest_time - last_active["timestamp"]).dt.total_seconds() / (24 * 3600)
    
    # 2. Calculate Sessions & Session Duration
    sess_df = df.dropna(subset=["session_id"])
    if not sess_df.empty:
        session_times = sess_df.groupby(["user_id", "session_id"])["timestamp"].agg(["min", "max"])
        session_times["duration"] = (session_times["max"] - session_times["min"]).dt.total_seconds() / 60.0
        
        user_sess = session_times.groupby("user_id").agg(
            session_count=("duration", "count"),
            session_duration_avg=("duration", "mean")
        ).reset_index()
    else:
        user_sess = pd.DataFrame({"user_id": df["user_id"].unique(), "session_count": 0, "session_duration_avg": 0.0})
        
    # 3. Calculate Purchases and Revenue
    purchases = df[df["event_name"] == "Purchase"].groupby("user_id").agg(
        total_purchases=("id", "count"),
        revenue_sum=("revenue", "sum")
    ).reset_index()
    
    # 4. Calculate Feature Usage
    features_list = ["Search", "Share", "Comment", "Like", "Bookmark", "Watch Video", "Invite Friend"]
    feature_events = df[df["event_name"].isin(features_list)]
    feature_counts = feature_events.groupby("user_id")["id"].count().reset_index(name="feature_usage_count")
    
    # 5. Support Tickets
    tickets = df[df["event_name"] == "Support Ticket"].groupby("user_id")["id"].count().reset_index(name="support_tickets")
    
    # 6. Basic User Demographics/Properties from first/last events
    demographics = df.sort_values(by="timestamp").groupby("user_id").first().reset_index()
    demographics["is_premium"] = demographics["plan"].isin(["Pro", "Enterprise"]).astype(int)
    demographics["is_android"] = (demographics["device"] == "Android").astype(int)
    user_demo = demographics[["user_id", "is_premium", "is_android"]]
    
    # Merge everything together
    features_df = pd.DataFrame({"user_id": df["user_id"].unique()})
    features_df = features_df.merge(last_active[["user_id", "inactive_days"]], on="user_id", how="left")
    features_df = features_df.merge(user_sess, on="user_id", how="left")
    features_df = features_df.merge(purchases, on="user_id", how="left")
    features_df = features_df.merge(feature_counts, on="user_id", how="left")
    features_df = features_df.merge(tickets, on="user_id", how="left")
    features_df = features_df.merge(user_demo, on="user_id", how="left")
    
    # Fill NAs
    features_df["session_count"] = features_df["session_count"].fillna(0)
    features_df["session_duration_avg"] = features_df["session_duration_avg"].fillna(0.0)
    features_df["total_purchases"] = features_df["total_purchases"].fillna(0)
    features_df["revenue_sum"] = features_df["revenue_sum"].fillna(0.0)
    features_df["feature_usage_count"] = features_df["feature_usage_count"].fillna(0)
    features_df["support_tickets"] = features_df["support_tickets"].fillna(0)
    features_df["is_premium"] = features_df["is_premium"].fillna(0)
    features_df["is_android"] = features_df["is_android"].fillna(0)
    
    # Churn Label Definition: Inactive for more than 7 days
    features_df["churned"] = (features_df["inactive_days"] > 7.0).astype(int)
    
    return features_df

def train_churn_model(df: pd.DataFrame) -> Tuple[RandomForestClassifier, List[str], Dict[str, Any]]:
    """Trains a Random Forest classifier to predict churn.
    
    Returns:
        model: Trained RandomForest model.
        feature_cols: List of features columns used.
        metrics: Dict containing accuracy, feature importances, and stats.
    """
    features_df = prepare_churn_features(df)
    
    if len(features_df) < 20:
        # Not enough data to train properly, return dummy
        rf = RandomForestClassifier(n_estimators=10, random_state=42)
        feature_cols = ["session_count", "session_duration_avg", "total_purchases", 
                        "feature_usage_count", "support_tickets", "is_premium", "is_android"]
        X_dummy = pd.DataFrame(np.random.randint(0, 5, size=(10, len(feature_cols))), columns=feature_cols)
        y_dummy = np.random.randint(0, 2, size=10)
        rf.fit(X_dummy, y_dummy)
        return rf, feature_cols, {
            "accuracy": 1.0, 
            "feature_importances": {c: 1.0/len(feature_cols) for c in feature_cols}, 
            "insufficient_data": True
        }
        
    feature_cols = [
        "session_count", 
        "session_duration_avg", 
        "total_purchases", 
        "feature_usage_count", 
        "support_tickets", 
        "is_premium", 
        "is_android"
    ]
    
    X = features_df[feature_cols]
    y = features_df["churned"]
    
    # Simple split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y if y.nunique() > 1 else None)
    
    rf = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
    rf.fit(X_train, y_train)
    
    # Accuracy on test
    accuracy = rf.score(X_test, y_test)
    
    # Feature importances
    importances = dict(zip(feature_cols, rf.feature_importances_))
    # Sort importances
    importances = {k: round(v, 4) for k, v in sorted(importances.items(), key=lambda item: item[1], reverse=True)}
    
    return rf, feature_cols, {
        "accuracy": round(float(accuracy), 2),
        "feature_importances": importances,
        "insufficient_data": False
    }

def predict_user_churn_risk(db: Session) -> pd.DataFrame:
    """Runs the trained churn model and generates risk scores for active users.
    
    Risk Level:
        - High Risk: Probability > 70%
        - Medium Risk: Probability 30% - 70%
        - Low Risk: Probability < 30%
    """
    df = load_events_df(db)
    if df.empty:
        return pd.DataFrame(columns=["user_id", "churn_probability", "risk_level"])
        
    features_df = prepare_churn_features(df)
    model, feature_cols, metrics = train_churn_model(df)
    
    # Predict probabilities
    X = features_df[feature_cols]
    probs = model.predict_proba(X)[:, 1] # Probability of churn
    
    features_df["churn_probability"] = (probs * 100).round(2)
    
    # Assign risk levels
    def get_risk_level(prob):
        if prob >= 70.0:
            return "High Risk"
        elif prob >= 30.0:
            return "Medium Risk"
        else:
            return "Low Risk"
            
    features_df["risk_level"] = features_df["churn_probability"].apply(get_risk_level)
    
    # Re-order and select outputs
    output_cols = [
        "user_id", "inactive_days", "session_count", "session_duration_avg", 
        "total_purchases", "feature_usage_count", "support_tickets", 
        "churn_probability", "risk_level"
    ]
    return features_df[output_cols].sort_values(by="churn_probability", ascending=False)
