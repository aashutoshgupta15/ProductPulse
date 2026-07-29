import pandas as pd
import numpy as np
from typing import List, Dict, Any, Tuple

def calculate_funnel(df: pd.DataFrame, steps: List[str]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Calculates sequential funnel conversion rates and statistics.
    
    Steps must be completed in order: step[i] must occur at or after step[i-1].
    """
    if df.empty or not steps:
        empty_funnel = pd.DataFrame(columns=[
            "step_index", "step_name", "user_count", "conversion_rate", 
            "drop_off_count", "drop_off_rate", "avg_time_to_next_sec"
        ])
        return empty_funnel, {"overall_conversion": 0.0, "bottleneck": None}

    # Group events by user and event_name, sorting by timestamp to get the first occurrence of each event
    df_sorted = df.sort_values(by=["user_id", "timestamp"])
    
    # Track the latest timestamp for each user's progress through the funnel
    # user_funnel_times: Dict[user_id, List[Optional[datetime]]]
    # We will initialize this for all users
    user_ids = df["user_id"].unique()
    user_progress = {uid: [None] * len(steps) for uid in user_ids}
    
    for uid, user_events in df_sorted.groupby("user_id"):
        current_time_limit = None
        for i, step in enumerate(steps):
            # Find the first occurrence of 'step' after current_time_limit
            step_events = user_events[user_events["event_name"] == step]
            if current_time_limit is not None:
                step_events = step_events[step_events["timestamp"] >= current_time_limit]
                
            if not step_events.empty:
                first_occurrence = step_events["timestamp"].iloc[0]
                user_progress[uid][i] = first_occurrence
                current_time_limit = first_occurrence
            else:
                # If they didn't complete this step, they can't complete subsequent steps
                break
                
    # Convert progress into a dataframe where columns represent steps
    progress_data = []
    for uid, times in user_progress.items():
        progress_data.append({"user_id": uid, **{f"step_{i}": t for i, t in enumerate(times)}})
        
    pdf = pd.DataFrame(progress_data)
    
    # Calculate counts and times for each step
    step_counts = []
    step_times = [0.0] * len(steps) # average time from step i-1 to step i
    
    for i in range(len(steps)):
        col = f"step_{i}"
        completed_users = pdf[pdf[col].notna()]
        step_counts.append(len(completed_users))
        
        # Calculate time between steps
        if i > 0:
            prev_col = f"step_{i-1}"
            converted = pdf[pdf[col].notna() & pdf[prev_col].notna()]
            if not converted.empty:
                time_diff = (converted[col] - converted[prev_col]).dt.total_seconds()
                step_times[i] = time_diff.mean()
            else:
                step_times[i] = 0.0

    # Build funnel conversion DataFrame
    funnel_rows = []
    first_step_count = step_counts[0] if step_counts else 0
    
    for i, step in enumerate(steps):
        count = step_counts[i]
        conv_rate = (count / first_step_count * 100) if first_step_count > 0 else 0.0
        
        if i == 0:
            drop_off_count = 0
            drop_off_rate = 0.0
        else:
            prev_count = step_counts[i-1]
            drop_off_count = prev_count - count
            drop_off_rate = (drop_off_count / prev_count * 100) if prev_count > 0 else 0.0
            
        funnel_rows.append({
            "step_index": i + 1,
            "step_name": step,
            "user_count": count,
            "conversion_rate": round(conv_rate, 2),
            "drop_off_count": drop_off_count,
            "drop_off_rate": round(drop_off_rate, 2),
            "avg_time_to_next_sec": round(step_times[i], 2)
        })
        
    funnel_df = pd.DataFrame(funnel_rows)
    
    # Find bottlenecks and overall stats
    overall_conversion = funnel_df.iloc[-1]["conversion_rate"] if not funnel_df.empty else 0.0
    
    # Bottleneck is the step with the highest drop-off rate (excluding step 1)
    bottleneck = None
    if len(funnel_df) > 1:
        bottleneck_row = funnel_df.iloc[1:].loc[funnel_df.iloc[1:]["drop_off_rate"].idxmax()]
        bottleneck = {
            "step_name": bottleneck_row["step_name"],
            "drop_off_rate": bottleneck_row["drop_off_rate"],
            "drop_off_count": int(bottleneck_row["drop_off_count"])
        }
        
    summary = {
        "overall_conversion": round(overall_conversion, 2),
        "total_converts": step_counts[-1] if step_counts else 0,
        "bottleneck": bottleneck
    }
    
    return funnel_df, summary
