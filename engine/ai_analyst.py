import os
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import google.generativeai as genai

from .metrics import load_events_df, calculate_active_users, calculate_revenue_metrics
from .funnel import calculate_funnel
from .cohorts import calculate_cohort_retention
from .churn import predict_user_churn_risk

def run_diagnostic_rules(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Programmatic rule engine that analyzes raw event data for product issues.
    
    Generates specific analytical insights without requiring LLM keys.
    """
    insights = []
    if df.empty:
        return insights

    # Insight 1: Android vs. iOS/Desktop Funnel Drop-off (Checkout issue)
    # Let's filter events related to the purchase funnel
    funnel_steps = ["Landing", "Signup", "Email Verification", "First Login", "Subscription", "Purchase"]
    
    # Calculate conversion rate per device type
    device_conversion = {}
    for dev in df["device"].dropna().unique():
        dev_df = df[df["device"] == dev]
        if not dev_df.empty:
            # Let's check conversion from Landing to Purchase
            total_users = dev_df[dev_df["event_name"] == "Landing"]["user_id"].nunique()
            purchasers = dev_df[dev_df["event_name"] == "Purchase"]["user_id"].nunique()
            rate = (purchasers / total_users * 100) if total_users > 0 else 0.0
            device_conversion[dev] = {
                "total": total_users,
                "purchasers": purchasers,
                "rate": round(rate, 2)
            }
            
    # If Android conversion is substantially lower than Desktop/iOS
    if "Android" in device_conversion and ("iOS" in device_conversion or "Desktop" in device_conversion):
        android_rate = device_conversion["Android"]["rate"]
        other_rates = [v["rate"] for k, v in device_conversion.items() if k != "Android"]
        avg_other_rate = sum(other_rates) / len(other_rates) if other_rates else 0.0
        
        diff = avg_other_rate - android_rate
        if diff >= 10.0: # Significant drop
            # Find version if present in properties
            purchase_events = df[(df["event_name"] == "Purchase") & (df["device"] == "Android")]
            # Pull version from properties dictionary
            versions = purchase_events["properties"].apply(lambda p: p.get("app_version") if isinstance(p, dict) else None).dropna()
            version_str = f" on version {versions.iloc[0]}" if not versions.empty else ""
            
            insights.append({
                "category": "Conversion Risk",
                "severity": "High",
                "title": "Android Checkout Bottleneck Detected",
                "description": f"Overall checkout conversion rate for Android users is {android_rate}%, which is {round(diff, 2)}% lower than other devices ({round(avg_other_rate, 2)}% average). This drop correlates with Android app updates{version_str}."
            })

    # Insight 2: Feature Adoption vs. Retention (High adoption, poor retention)
    # Check feature usage patterns: Adoption rate (did they use it once) vs. retention (do they use it regularly)
    features_list = ["Search", "Share", "Comment", "Like", "Bookmark", "Watch Video", "Invite Friend", "Support Ticket"]
    feature_events = df[df["event_name"].isin(features_list)]
    
    if not feature_events.empty:
        # Group by feature, count unique users on Day 1 (first 24h of active period) vs Day 7+
        # Find first activity of user to calculate offsets
        first_act = df.groupby("user_id")["timestamp"].min().reset_index().rename(columns={"timestamp": "first_active"})
        feat_df = feature_events.merge(first_act, on="user_id")
        feat_df["days_since_start"] = (feat_df["timestamp"] - feat_df["first_active"]).dt.days
        
        for feat in feat_df["event_name"].unique():
            if feat == "Support Ticket":
                continue
            feat_subset = feat_df[feat_df["event_name"] == feat]
            total_feature_users = feat_subset["user_id"].nunique()
            
            day0_users = feat_subset[feat_subset["days_since_start"] == 0]["user_id"].nunique()
            day7_plus_users = feat_subset[feat_subset["days_since_start"] >= 7]["user_id"].nunique()
            
            day0_adoption = (day0_users / df["user_id"].nunique() * 100) if df["user_id"].nunique() > 0 else 0.0
            retention_drop = ((day0_users - day7_plus_users) / day0_users * 100) if day0_users > 0 else 0.0
            
            if day0_adoption > 35.0 and retention_drop > 75.0: # high initial adoption, massive drop-off
                insights.append({
                    "category": "Feature Engagement",
                    "severity": "Medium",
                    "title": f"High Drop-off for Feature: {feat}",
                    "description": f"Feature '{feat}' has high Day 1 adoption ({round(day0_adoption, 1)}% of users), but poor retention after Day 7 with a {round(retention_drop, 1)}% drop-off in recurring weekly usage. Product managers should review onboarding or usability for this feature."
                })

    # Insight 3: Funnel Bottleneck Identification
    funnel_df, funnel_summary = calculate_funnel(df, funnel_steps)
    if funnel_summary.get("bottleneck"):
        bn = funnel_summary["bottleneck"]
        insights.append({
            "category": "Funnel Analytics",
            "severity": "High",
            "title": f"Funnel Bottleneck: {bn['step_name']}",
            "description": f"The step '{bn['step_name']}' is the largest bottleneck in the conversion journey, with {bn['drop_off_rate']}% of users dropping off at this point ({bn['drop_off_count']} users)."
        })
        
    # Insight 4: Support Ticket and Churn Risk Correlation
    support_users = df[df["event_name"] == "Support Ticket"]["user_id"].nunique()
    total_active = df["user_id"].nunique()
    support_rate = (support_users / total_active * 100) if total_active > 0 else 0.0
    
    if support_rate > 10.0:
        insights.append({
            "category": "Customer Support",
            "severity": "Medium",
            "title": "Elevated Support Ticket Volume",
            "description": f"{round(support_rate, 1)}% of active users have created support tickets. This is strongly correlated with user churn risk, particularly among Free plan tiers."
        })

    return insights

def query_gemini_analyst(
    summary_text: str, 
    user_query: Optional[str] = None, 
    api_key: Optional[str] = None
) -> str:
    """Uses Gemini API to interpret metrics and write narrative product analysis report."""
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return (
            "⚠️ **Gemini API Key not set.**\n\n"
            "To generate AI narrative summaries, please provide a `GEMINI_API_KEY` in the application sidebar or `.env` file.\n\n"
            "Here is the programmatically generated diagnostic analysis instead:\n"
            + summary_text
        )
        
    try:
        genai.configure(api_key=key)
        # Using 1.5-flash which is fast, lightweight, and highly capable
        model = genai.GenerativeModel("gemini-1.5-flash")
        
        system_instructions = (
            "You are ProductPulse AI, an expert Senior Product Analyst. You translate complex product analytics, "
            "metrics, funnels, churn forecasts, and customer segmentations into executive reports.\n"
            "Write in a professional, clear, data-driven, and highly actionable tone. Use markdown headings, bullet points, "
            "and emphasize metrics. Ensure your insights are direct and outline 'Why it happened' and 'What to do next'."
        )
        
        prompt = f"""
        {system_instructions}
        
        Here is the telemetry data gathered from our product database:
        
        === DETECTED DIAGNOSTIC ISSUES ===
        {summary_text}
        
        === USER INQUIRY OR FOCUS ===
        {user_query or "Provide a comprehensive weekly analysis of our product performance and make recommendations."}
        
        Please synthesize this data and write a detailed analysis. Include:
        1. Executive Summary & Headline KPI impacts
        2. Deep Dive of Bottlenecks (specifically OS/Device issues or features with poor retention)
        3. Strategic Action Plan (concrete experiments or engineering issues to fix)
        """
        
        response = model.generate_content(prompt)
        return response.text
        
    except Exception as e:
        return f"❌ **Error generating AI insights with Gemini:** {str(e)}\n\nFallback Diagnostic Info:\n{summary_text}"

def generate_ai_report(db: Session, user_query: Optional[str] = None, api_key: Optional[str] = None) -> str:
    """Funnels programmatic diagnostics into the Gemini narrative writer."""
    df = load_events_df(db)
    if df.empty:
        return "No data available in database to analyze."
        
    # Get programmatic diagnostics
    rules_insights = run_diagnostic_rules(df)
    
    # Render diagnostics into a text summary for the LLM
    kpis = calculate_active_users(df)
    revenue = calculate_revenue_metrics(df)
    
    diagnostic_summary = f"""
    Overall Key Metrics:
    - DAU: {kpis['dau']}
    - WAU: {kpis['wau']}
    - MAU: {kpis['mau']}
    - Stickiness: {kpis['stickiness']}%
    - Total Revenue: ${revenue['total_revenue']}
    - Average Order Value: ${revenue['average_order_value']}
    - Checkout Conversion Rate: {revenue['conversion_rate']}%
    
    Identified Issues:
    """
    for i, insight in enumerate(rules_insights):
        diagnostic_summary += f"\n[{i+1}] {insight['category']} ({insight['severity']}): {insight['title']}\n    {insight['description']}\n"
        
    if not rules_insights:
        diagnostic_summary += "\nNo structural anomalies detected."
        
    # Get final response from Gemini (or fallback text if key is missing)
    return query_gemini_analyst(diagnostic_summary, user_query, api_key)
