import numpy as np
import math
import pandas as pd
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from .metrics import load_events_df

def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function using math.erf."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def z_test_proportions(
    success_control: int, 
    n_control: int, 
    success_treatment: int, 
    n_treatment: int
) -> Dict[str, Any]:
    """Calculates Z-test statistics for two independent proportions (conversion rates)."""
    if n_control == 0 or n_treatment == 0:
        return {
            "p_control": 0.0, "p_treatment": 0.0, "uplift": 0.0,
            "z_score": 0.0, "p_value": 1.0, "significant": False,
            "ci_lower": 0.0, "ci_upper": 0.0, "recommendation": "Inconclusive / Add data"
        }
        
    p_c = success_control / n_control
    p_t = success_treatment / n_treatment
    
    # Relative Uplift
    uplift = ((p_t - p_c) / p_c * 100) if p_c > 0 else 0.0
    
    # Pooled proportion
    p_pooled = (success_control + success_treatment) / (n_control + n_treatment)
    
    # Standard Error (pooled)
    se_pooled = math.sqrt(p_pooled * (1 - p_pooled) * (1/n_control + 1/n_treatment))
    
    # Z-score
    if se_pooled == 0:
        z = 0.0
    else:
        z = (p_t - p_c) / se_pooled
        
    # Two-tailed p-value
    p_val = 2 * (1 - norm_cdf(abs(z)))
    
    # 95% Confidence Interval for difference
    se_diff = math.sqrt((p_c * (1 - p_c) / n_control) + (p_t * (1 - p_t) / n_treatment))
    margin_of_error = 1.96 * se_diff
    diff = p_t - p_c
    ci_lower = (diff - margin_of_error) * 100
    ci_upper = (diff + margin_of_error) * 100
    
    significant = p_val < 0.05
    
    # Recommendation text
    if significant:
        if uplift > 0:
            recommendation = "🟢 Ship! The treatment shows a statistically significant positive uplift."
        else:
            recommendation = "🔴 Don't Ship! The treatment shows a statistically significant negative drop."
    else:
        recommendation = "⚪ Keep Running. The result is inconclusive. More samples needed."
        
    return {
        "p_control": round(p_c * 100, 2),
        "p_treatment": round(p_t * 100, 2),
        "uplift": round(uplift, 2),
        "z_score": round(z, 4),
        "p_value": round(p_val, 5),
        "significant": significant,
        "ci_lower": round(ci_lower, 2),
        "ci_upper": round(ci_upper, 2),
        "recommendation": recommendation
    }

def analyze_ab_test(db: Session, test_event_name: str = "Purchase") -> Dict[str, Any]:
    """Analyzes A/B test results from database events.
    
    Assigns users based on their 'ab_test_group' property.
    Calculates conversion rate of the test_event_name.
    """
    df = load_events_df(db)
    if df.empty:
        return {"error": "No event data available."}
        
    # Get group mapping for users
    # Group assignment is tracked in event properties e.g., 'ab_test_group' = 'control' / 'treatment'
    df["ab_group"] = df["properties"].apply(lambda p: p.get("ab_test_group") if isinstance(p, dict) else None)
    
    # Filter for events that have ab_group set
    df_ab = df[df["ab_group"].isin(["control", "treatment"])]
    if df_ab.empty:
        return {"error": "No events mapped to 'control' or 'treatment' groups."}
        
    # Total users in control/treatment
    group_sizes = df_ab.groupby("ab_group")["user_id"].nunique()
    n_control = int(group_sizes.get("control", 0))
    n_treatment = int(group_sizes.get("treatment", 0))
    
    # Success count (users in each group who triggered test_event_name)
    event_users = df_ab[df_ab["event_name"] == test_event_name].groupby("ab_group")["user_id"].nunique()
    success_control = int(event_users.get("control", 0))
    success_treatment = int(event_users.get("treatment", 0))
    
    stats = z_test_proportions(success_control, n_control, success_treatment, n_treatment)
    
    # Add count details
    stats.update({
        "control_size": n_control,
        "treatment_size": n_treatment,
        "control_conversions": success_control,
        "treatment_conversions": success_treatment,
        "metric_name": f"{test_event_name} Conversion Rate"
    })
    
    return stats
