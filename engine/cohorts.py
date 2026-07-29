import pandas as pd
import numpy as np
from typing import Tuple

def calculate_cohort_retention(df: pd.DataFrame, cohort_type: str = "weekly") -> pd.DataFrame:
    """Calculates weekly or monthly user cohort retention matrix.
    
    Returns a DataFrame pivoted with Cohort name as index, Cohort Size,
    and retention rates for index 0, 1, 2, 3... periods as columns.
    """
    if df.empty:
        return pd.DataFrame()
        
    df = df.copy()
    
    # 1. Determine cohort based on user's first activity date
    user_first_activity = df.groupby("user_id")["timestamp"].min().reset_index()
    user_first_activity.rename(columns={"timestamp": "first_active"}, inplace=True)
    
    # Merge first active date back into the main DataFrame
    df = df.merge(user_first_activity, on="user_id")
    
    # 2. Assign cohort period labels and active period numbers
    if cohort_type == "weekly":
        # Extract week identifier (e.g., '2026-W28')
        df["cohort"] = df["first_active"].dt.to_period("W").dt.strftime("%Y-W%U")
        
        # Calculate active week offset
        df["active_period"] = ((df["timestamp"] - df["first_active"]).dt.days / 7).astype(int)
    else: # monthly
        # Extract month identifier (e.g., '2026-07')
        df["cohort"] = df["first_active"].dt.to_period("M").astype(str)
        
        # Calculate active month offset (using months difference)
        df["active_period"] = (
            (df["timestamp"].dt.year - df["first_active"].dt.year) * 12 + 
            (df["timestamp"].dt.month - df["first_active"].dt.month)
        )
        
    # Group by cohort and active period to count unique users returning
    cohort_data = df.groupby(["cohort", "active_period"])["user_id"].nunique().reset_index()
    cohort_data.rename(columns={"user_id": "active_users"}, inplace=True)
    
    # Pivot cohort data to create a matrix
    cohort_pivot = cohort_data.pivot(index="cohort", columns="active_period", values="active_users")
    
    # Fill missing periods with 0
    cohort_pivot = cohort_pivot.fillna(0)
    
    # Cohort size is the count of users in Period 0 (when they joined)
    if 0 not in cohort_pivot.columns:
        # If no users have a period 0, cohort analysis is invalid/empty
        return pd.DataFrame()
        
    cohort_sizes = cohort_pivot[0]
    
    # Calculate retention rates: divide each column by Cohort Size
    retention_matrix = cohort_pivot.divide(cohort_sizes, axis=0) * 100
    retention_matrix = retention_matrix.round(1)
    
    # Add Cohort Size as the first column in the final output
    retention_matrix.insert(0, "Cohort Size", cohort_sizes.astype(int))
    
    return retention_matrix
