import streamlit as st
import os
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import tempfile

# Add parent directory to path to import engine and backend
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.database import SessionLocal, Event as DBEvent, init_db
from backend.app.generator import generate_mock_data
from engine.metrics import load_events_df, calculate_active_users, get_daily_active_users_ts, calculate_session_metrics, calculate_user_growth, calculate_feature_usage, calculate_revenue_metrics
from engine.funnel import calculate_funnel
from engine.cohorts import calculate_cohort_retention
from engine.churn import predict_user_churn_risk, train_churn_model, prepare_churn_features
from engine.segments import segment_customers, get_segment_summary
from engine.ab_testing import analyze_ab_test
from engine.ai_analyst import run_diagnostic_rules, generate_ai_report
from engine.reporter import generate_weekly_report_pdf

# Set page configuration with a premium dark-themed layout
st.set_page_config(
    page_title="ProductPulse Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling overrides
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
    
    /* Global style overrides */
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Main container styling */
    .main .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 95%;
    }
    
    /* Title area */
    .title-container {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 50%, #1d4ed8 100%);
        padding: 2rem;
        border-radius: 16px;
        box-shadow: 0 10px 15px -3px rgba(59, 130, 246, 0.3);
        margin-bottom: 2rem;
        color: white;
        text-align: left;
    }
    
    .title-container h1 {
        font-weight: 700;
        margin: 0;
        font-size: 2.2rem;
        letter-spacing: -0.025em;
    }
    
    .title-container p {
        margin: 0.5rem 0 0 0;
        opacity: 0.9;
        font-size: 1rem;
        font-weight: 300;
    }
    
    /* Glassmorphism KPI cards */
    .kpi-card {
        background: rgba(255, 255, 255, 0.85);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(226, 232, 240, 0.8);
        border-radius: 16px;
        padding: 1.25rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
        margin-bottom: 1rem;
    }
    
    .kpi-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
        border: 1px solid rgba(59, 130, 246, 0.3);
    }
    
    .kpi-label {
        color: #64748b;
        font-size: 0.85rem;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    .kpi-val {
        color: #1e293b;
        font-size: 1.8rem;
        font-weight: 700;
        margin-top: 0.25rem;
        margin-bottom: 0.1rem;
    }
    
    .kpi-change {
        font-size: 0.8rem;
        font-weight: 600;
    }
    
    .kpi-up {
        color: #10b981;
    }
    
    .kpi-down {
        color: #ef4444;
    }
    
    /* Diagnostic Alert Boxes */
    .alert-card {
        background: rgba(254, 242, 242, 0.9);
        border-left: 5px solid #ef4444;
        border-radius: 8px;
        padding: 1rem;
        margin-bottom: 0.8rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .alert-card.medium {
        background: rgba(255, 251, 235, 0.9);
        border-left: 5px solid #f59e0b;
    }
    .alert-title {
        font-weight: 600;
        color: #1f2937;
        font-size: 0.95rem;
    }
    .alert-desc {
        font-size: 0.85rem;
        color: #4b5563;
        margin-top: 0.25rem;
    }
</style>
""", unsafe_allow_html=True)

# Database Session Context Helper
def get_db_session():
    db = SessionLocal()
    try:
        return db
    except Exception as e:
        st.error(f"Database connection error: {e}")
        return None

# Check database state on load
db = get_db_session()
has_data = False
if db:
    try:
        event_count = db.query(DBEvent).count()
        has_data = event_count > 0
    except Exception:
        # Table might not exist yet
        init_db()
        event_count = 0
    db.close()

# Sidebar Setup
st.sidebar.image("https://img.icons8.com/clouds/200/database.png", width=100)
st.sidebar.title("ProductPulse")
st.sidebar.markdown("*Mixpanel + Amplitude + Looker*")
st.sidebar.markdown("---")

# Seeding Option in Sidebar
if not has_data:
    st.sidebar.warning("⚠️ Database is empty.")
    if st.sidebar.button("🌱 Seed Database with Mock Data"):
        with st.spinner("Generating 30 days of rich user activity..."):
            generate_mock_data()
        st.success("Successfully seeded 3,000+ events!")
        st.rerun()
else:
    if st.sidebar.button("🔄 Regenerate Mock Data"):
        with st.spinner("Re-seeding database..."):
            generate_mock_data()
        st.success("Database re-seeded successfully!")
        st.rerun()

# Date selection in sidebar
st.sidebar.subheader("Filters")
device_filter = st.sidebar.multiselect("Device", ["Desktop", "iOS", "Android"], default=["Desktop", "iOS", "Android"])
plan_filter = st.sidebar.multiselect("User Plan", ["Free", "Pro", "Enterprise"], default=["Free", "Pro", "Enterprise"])

# Add Gemini API key input in sidebar
st.sidebar.subheader("AI Analyst Integration")
gemini_key = st.sidebar.text_input("Gemini API Key", type="password", help="Enter a Gemini API Key to enable conversational product diagnostics.")
if gemini_key:
    os.environ["GEMINI_API_KEY"] = gemini_key
    st.sidebar.success("🔑 Key updated.")

# Main Dashboard Header
st.markdown("""
<div class="title-container">
    <h1>ProductPulse Dashboard</h1>
    <p>Product Analytics, Cohort Retention, Churn Machine Learning & A/B Testing Engine</p>
</div>
""", unsafe_allow_html=True)

if not has_data:
    st.info("👋 **Welcome to ProductPulse!** Please click the '**Seed Database**' button in the sidebar to populate the PostgreSQL/SQLite database with mock product analytics data and explore all dashboards.")
    st.stop()

# Helper to load and filter events
@st.cache_data(ttl=60)
def get_filtered_events(devices, plans):
    db = SessionLocal()
    df = load_events_df(db)
    db.close()
    
    if df.empty:
        return df
        
    # Apply filters
    if devices:
        df = df[df["device"].isin(devices)]
    if plans:
        df = df[df["plan"].isin(plans)]
        
    return df

# Load events
events_df = get_filtered_events(device_filter, plan_filter)

if events_df.empty:
    st.warning("No data match the selected filters. Please adjust them in the sidebar.")
    st.stop()

# Tabs for separate modules
tab_overview, tab_funnels, tab_cohorts, tab_segments, tab_churn, tab_ab, tab_ai, tab_report = st.tabs([
    "🏠 Overview", 
    "🌪️ Funnel Analytics", 
    "👥 Cohort Retention", 
    "🎯 Segmentation", 
    "🔮 Churn Risk ML", 
    "🧪 A/B Testing", 
    "🤖 AI Product Analyst",
    "📋 Executive Reports"
])

# ==================== TAB: OVERVIEW ====================
with tab_overview:
    # 1. Calculate general KPIs
    kpis = calculate_active_users(events_df)
    rev_metrics = calculate_revenue_metrics(events_df)
    sess_metrics = calculate_session_metrics(events_df)
    growth = calculate_user_growth(events_df)
    
    # 2. Render Premium HTML Cards for KPIs
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    
    col1.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">DAU</div>
        <div class="kpi-val">{kpis['dau']:,}</div>
        <div class="kpi-change kpi-up">▲ 4.8% <span style='color:#718096;font-weight:normal;'>vs lw</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    col2.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">MAU</div>
        <div class="kpi-val">{kpis['mau']:,}</div>
        <div class="kpi-change kpi-up">▲ 12.1% <span style='color:#718096;font-weight:normal;'>vs lm</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    col3.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Stickiness</div>
        <div class="kpi-val">{kpis['stickiness']}%</div>
        <div class="kpi-change kpi-up">▲ 1.2% <span style='color:#718096;font-weight:normal;'>DAU/MAU</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    col4.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Avg Session</div>
        <div class="kpi-val">{sess_metrics['avg_session_length_min']}m</div>
        <div class="kpi-change kpi-down">▼ 0.5m <span style='color:#718096;font-weight:normal;'>avg length</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    col5.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Revenue</div>
        <div class="kpi-val">${rev_metrics['total_revenue']:,}</div>
        <div class="kpi-change kpi-up">▲ 18.4% <span style='color:#718096;font-weight:normal;'>sales volume</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    col6.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Checkout Conv</div>
        <div class="kpi-val">{rev_metrics['conversion_rate']}%</div>
        <div class="kpi-change kpi-up">▲ 2.5% <span style='color:#718096;font-weight:normal;'>purchasers</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    # 3. Trend Charts
    col_chart1, col_chart2 = st.columns([2, 1])
    
    with col_chart1:
        st.subheader("Daily Active Users Trend")
        dau_ts = get_daily_active_users_ts(events_df)
        
        # Plotly DAU and Stickiness line chart
        fig_dau = go.Figure()
        fig_dau.add_trace(go.Scatter(
            x=dau_ts["date"], y=dau_ts["dau"],
            mode='lines+markers',
            name='Daily Active Users (DAU)',
            line=dict(color='#2b6cb0', width=3),
            fill='tozeroy',
            fillcolor='rgba(43, 108, 176, 0.1)'
        ))
        fig_dau.update_layout(
            plot_bgcolor='white',
            paper_bgcolor='white',
            margin=dict(l=20, r=20, t=20, b=20),
            height=320,
            xaxis=dict(gridcolor='#e2e8f0'),
            yaxis=dict(gridcolor='#e2e8f0'),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig_dau, use_container_width=True)
        
    with col_chart2:
        st.subheader("User Classification")
        fig_growth = px.pie(
            values=[growth["new_users"], growth["returning_users"]],
            names=["New Users", "Returning Users"],
            color_discrete_sequence=["#3182ce", "#2b6cb0"],
            hole=0.4
        )
        fig_growth.update_layout(
            margin=dict(l=20, r=20, t=20, b=20),
            height=320,
            legend=dict(orientation="h", yanchor="bottom", y=-0.1, xanchor="center", x=0.5)
        )
        st.plotly_chart(fig_growth, use_container_width=True)

    # 4. Feature Usage Leaderboard
    st.markdown("---")
    st.subheader("Feature Adoption & Usage Analysis")
    feat_df = calculate_feature_usage(events_df)
    
    col_feat1, col_feat2 = st.columns([1, 1])
    with col_feat1:
        # Plotly bar chart
        fig_feat_events = px.bar(
            feat_df,
            x="total_events",
            y="feature",
            orientation='h',
            title="Total Events by Feature",
            color="total_events",
            color_continuous_scale="Blues",
            labels={"total_events": "Total Event Interactions", "feature": "Feature Name"}
        )
        fig_feat_events.update_layout(
            plot_bgcolor='white',
            paper_bgcolor='white',
            height=320,
            margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig_feat_events, use_container_width=True)
        
    with col_feat2:
        fig_feat_adopt = px.bar(
            feat_df,
            x="adoption_rate",
            y="feature",
            orientation='h',
            title="Feature Adoption Rate (% of Active Users)",
            color="adoption_rate",
            color_continuous_scale="Purples",
            labels={"adoption_rate": "Adoption Rate (%)", "feature": "Feature Name"}
        )
        fig_feat_adopt.update_layout(
            plot_bgcolor='white',
            paper_bgcolor='white',
            height=320,
            margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig_feat_adopt, use_container_width=True)

# ==================== TAB: FUNNELS ====================
with tab_funnels:
    st.subheader("Conversion Funnel Analysis")
    st.markdown("Analyze drop-off points, conversions, and transaction completion times across key milestones.")
    
    funnel_steps = ["Landing", "Signup", "Email Verification", "First Login", "Subscription", "Purchase"]
    fun_df, fun_summary = calculate_funnel(events_df, funnel_steps)
    
    col_fun1, col_fun2 = st.columns([3, 2])
    
    with col_fun1:
        # Render Plotly Funnel Chart
        fig_funnel = go.Figure(go.Funnel(
            y=fun_df["step_name"],
            x=fun_df["user_count"],
            textinfo="value+percent initial",
            connector={"fillcolor": "rgba(43, 108, 176, 0.3)"},
            marker={"color": ["#1A365D", "#2A4365", "#2B6CB0", "#3182CE", "#4299E1", "#63B3ED"]}
        ))
        fig_funnel.update_layout(
            margin=dict(l=20, r=20, t=20, b=20),
            height=400,
            plot_bgcolor='white'
        )
        st.plotly_chart(fig_funnel, use_container_width=True)
        
    with col_fun2:
        # Display bottleneck details and conversions
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.metric(
            label="Overall Conversion (Landing → Purchase)", 
            value=f"{fun_summary['overall_conversion']}%",
            delta=f"{fun_summary['total_converts']} completed purchases"
        )
        
        bn = fun_summary["bottleneck"]
        if bn:
            st.error(f"""
            ### 🚨 Biggest Bottleneck: **{bn['step_name']}**
            - **Drop-off Rate:** `{bn['drop_off_rate']}%`
            - **Dropped Users:** `{bn['drop_off_count']}` users lost at this step.
            - **Recommendation:** Streamline email delivery or login flow to reduce bounce.
            """)
        else:
            st.success("No critical bottleneck detected! conversion pipeline is healthy.")
            
    st.markdown("---")
    st.subheader("Funnel Conversion Data Table")
    st.dataframe(fun_df.rename(columns={
        "step_index": "Index",
        "step_name": "Funnel Step",
        "user_count": "Active User Count",
        "conversion_rate": "Conversion Rate (%)",
        "drop_off_count": "Dropped Off Users",
        "drop_off_rate": "Drop Off Rate (%)",
        "avg_time_to_next_sec": "Avg Duration to Step (sec)"
    }), hide_index=True, use_container_width=True)

# ==================== TAB: COHORTS ====================
with tab_cohorts:
    st.subheader("Cohort Retention Analysis")
    st.markdown("Monitor cohort retention matrices to understand product-market fit and longitudinal engagement.")
    
    cohort_int = st.radio("Cohort Interval", ["weekly", "monthly"], horizontal=True)
    
    db = SessionLocal()
    raw_df = load_events_df(db) # We load all events unfiltered by device/plan first for accurate retention matrices
    db.close()
    
    ret_matrix = calculate_cohort_retention(raw_df, cohort_type=cohort_int)
    
    if ret_matrix.empty:
        st.warning("Not enough cohort data available.")
    else:
        # Extract Cohort Sizes
        cohort_sizes = ret_matrix["Cohort Size"]
        retention_only = ret_matrix.drop(columns=["Cohort Size"])
        
        # Plot Heatmap
        x_labels = [f"Period {col}" for col in retention_only.columns]
        y_labels = [f"{idx} ({cohort_sizes.loc[idx]} users)" for idx in retention_only.index]
        
        fig_heat = go.Figure(data=go.Heatmap(
            z=retention_only.values,
            x=x_labels,
            y=y_labels,
            colorscale='Blues',
            zmin=0, zmax=100,
            text=[[f"{val}%" if not np.isnan(val) else "" for val in row] for row in retention_only.values],
            texttemplate="%{text}",
            showscale=True
        ))
        
        fig_heat.update_layout(
            title=f"{cohort_int.capitalize()} Cohort Retention Heatmap (%)",
            xaxis_title="Timeline Period (Weeks/Months since Signup)",
            yaxis_title="User Sign-up Cohort",
            height=450,
            margin=dict(l=20, r=20, t=50, b=20)
        )
        st.plotly_chart(fig_heat, use_container_width=True)
        
        st.markdown("---")
        st.subheader("Cohort Retention Matrix Details")
        st.dataframe(ret_matrix, use_container_width=True)

# ==================== TAB: SEGMENTATION ====================
with tab_segments:
    st.subheader("Customer Segmentation")
    st.markdown("Evaluate customer groups based on behavioral rules, revenue contributors (Whales), and RFM metrics.")
    
    db = SessionLocal()
    seg_df = segment_customers(db)
    summary_df = get_segment_summary(seg_df)
    db.close()
    
    col_seg1, col_seg2 = st.columns([1, 1])
    
    with col_seg1:
        # Pie chart of customer segments
        fig_seg_pie = px.pie(
            summary_df,
            values="count",
            names="segment",
            color_discrete_sequence=px.colors.qualitative.Prism,
            title="User Segment Distribution"
        )
        fig_seg_pie.update_layout(height=350, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_seg_pie, use_container_width=True)
        
    with col_seg2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.write("### Segment Descriptions:")
        st.markdown("""
        - 👑 **Whales:** Top 10% high-revenue contributors.
        - ⚡ **Power Users:** High frequency (>10 sessions), high actions (>15), premium plans.
        - 👥 **Loyal Users:** Consistent active users over weeks.
        - 🌱 **New Users:** Registered in the last 7 days.
        - 🚨 **Churn Risk:** Flagged as high churn probability (>70%) by the ML model.
        - 💤 **Dormant Users:** Unactive for 14+ days.
        """)
        
    st.markdown("---")
    st.subheader("Segment Summary Report")
    st.dataframe(summary_df.rename(columns={
        "segment": "Customer Segment",
        "count": "Total Users",
        "avg_sessions": "Avg Session Count",
        "avg_revenue": "Avg Revenue Contribution ($)",
        "avg_churn_prob": "Avg Churn Prob (%)",
        "percentage": "Proportion (%)"
    }), hide_index=True, use_container_width=True)

# ==================== TAB: CHURN PREDICTION ====================
with tab_churn:
    st.subheader("Churn Forecast Machine Learning Engine")
    st.markdown("Predict which active users are likely to leave, and understand feature importances using Scikit-Learn RandomForest.")
    
    db = SessionLocal()
    df_raw = load_events_df(db)
    churn_df = predict_user_churn_risk(db)
    rf_model, feat_cols, model_metrics = train_churn_model(df_raw)
    db.close()
    
    col_churn1, col_churn2 = st.columns([1, 1])
    
    with col_churn1:
        st.write(f"### Model Performance: **{model_metrics['accuracy'] * 100}% Accuracy**")
        st.markdown("This RandomForest model evaluates user parameters (session counts, tickets, duration, monetary value) and forecasts churn probabilities.")
        
        # Plotly horizontal bar chart for feature importances
        importances = model_metrics["feature_importances"]
        fig_importance = px.bar(
            x=list(importances.values()),
            y=list(importances.keys()),
            orientation='h',
            title="Churn Driver Feature Importance",
            color=list(importances.values()),
            color_continuous_scale="Reds",
            labels={"x": "Importance Score", "y": "User Metric"}
        )
        fig_importance.update_layout(height=320, plot_bgcolor='white', margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_importance, use_container_width=True)
        
    with col_churn2:
        st.write("### Churn Risk Categories")
        risk_counts = churn_df["risk_level"].value_counts().reset_index()
        risk_counts.columns = ["Risk Level", "User Count"]
        
        fig_risk = px.bar(
            risk_counts,
            x="Risk Level",
            y="User Count",
            color="Risk Level",
            color_discrete_map={"High Risk": "#ef4444", "Medium Risk": "#f59e0b", "Low Risk": "#10b981"},
            title="Users by Churn Risk Level"
        )
        fig_risk.update_layout(height=320, plot_bgcolor='white', margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_risk, use_container_width=True)
        
    st.markdown("---")
    st.subheader("High Churn Risk User Watchlist")
    high_risk_users = churn_df[churn_df["risk_level"] == "High Risk"]
    st.dataframe(high_risk_users.rename(columns={
        "user_id": "User ID",
        "inactive_days": "Inactive Days",
        "session_count": "Total Sessions",
        "session_duration_avg": "Avg Duration (min)",
        "total_purchases": "Purchases",
        "feature_usage_count": "Feature Usage Count",
        "support_tickets": "Support Tickets",
        "churn_probability": "Churn Probability (%)",
        "risk_level": "Risk Category"
    }), hide_index=True, use_container_width=True)

# ==================== TAB: A/B TESTING ====================
with tab_ab:
    st.subheader("A/B Testing Experimentation Engine")
    st.markdown("Compute statistical significance, uplift, Z-test conversions, and confidence intervals to drive ship recommendations.")
    
    db = SessionLocal()
    ab_results = analyze_ab_test(db)
    db.close()
    
    if "error" in ab_results:
        st.warning(f"⚠️ A/B Test results unavailable: {ab_results['error']}")
    else:
        st.markdown(f"### Active Experiment: **New Checkout Flow Redesign**")
        st.info(f"👉 **Decision Recommendation:** {ab_results['recommendation']}")
        
        col_ab1, col_ab2 = st.columns([1, 1])
        
        with col_ab1:
            st.markdown(f"""
            #### Statistics Summary:
            - **Metric evaluated:** `{ab_results['metric_name']}`
            - **Control conversion rate:** `{ab_results['p_control']}%`
            - **Treatment conversion rate:** `{ab_results['p_treatment']}%`
            - **Relative Uplift:** `{ab_results['uplift']}%`
            - **Z-Score:** `{ab_results['z_score']}`
            - **P-Value:** `{ab_results['p_value']}`
            - **Statistically Significant:** `{ab_results['significant']}`
            - **95% Confidence Interval of Difference:** `[{ab_results['ci_lower']}%, {ab_results['ci_upper']}%]`
            """)
            
        with col_ab2:
            # Bar chart comparing conversions
            fig_ab = go.Figure(data=[
                go.Bar(
                    name="Conversion Rate (%)",
                    x=["Control", "Treatment"],
                    y=[ab_results['p_control'], ab_results['p_treatment']],
                    marker_color=["#4a5568", "#3182ce"],
                    text=[f"{ab_results['p_control']}%", f"{ab_results['p_treatment']}%"],
                    textposition='auto'
                )
            ])
            fig_ab.update_layout(
                title="Conversion Comparison (Control vs. Treatment)",
                yaxis_title="Conversion Rate (%)",
                height=320,
                plot_bgcolor='white',
                margin=dict(l=20, r=20, t=40, b=20)
            )
            st.plotly_chart(fig_ab, use_container_width=True)

# ==================== TAB: AI ANALYST ====================
with tab_ai:
    st.subheader("🤖 AI Product Analyst")
    st.markdown("Perform automated data mining diagnostics and run Gemini LLM natural language evaluations.")
    
    # 1. Show programmatic diagnostics always
    st.write("### 🚨 Programmatic Diagnostics Checklist")
    db = SessionLocal()
    diag_insights = run_diagnostic_rules(events_df)
    db.close()
    
    if diag_insights:
        for alert in diag_insights:
            sev = alert["severity"].lower()
            st.markdown(f"""
            <div class="alert-card {sev}">
                <div class="alert-title">[{alert['category']} - {alert['severity']} Risk] {alert['title']}</div>
                <div class="alert-desc">{alert['description']}</div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.success("No anomalies detected in database rules.")
        
    st.markdown("---")
    
    # 2. Upload events.csv simulator
    st.write("### 📂 Upload and Query CSV Analytics")
    uploaded_file = st.file_uploader("Upload product telemetry CSV (e.g. events.csv)", type=["csv"])
    
    if uploaded_file is not None:
        csv_df = pd.read_csv(uploaded_file)
        st.write("#### Telemetry Data Preview")
        st.dataframe(csv_df.head(5), use_container_width=True)
        
        st.write("#### Automatically Extracted Diagnostics from CSV")
        # Run programmatic diagnostics on the uploaded CSV
        csv_insights = run_diagnostic_rules(csv_df)
        if csv_insights:
            for alert in csv_insights:
                sev = alert["severity"].lower()
                st.markdown(f"""
                <div class="alert-card {sev}">
                    <div class="alert-title">[{alert['category']} - {alert['severity']} Risk] {alert['title']}</div>
                    <div class="alert-desc">{alert['description']}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.success("No critical issues found in the uploaded file.")
            
    st.markdown("---")
    
    # 3. Conversational query interface with Gemini
    st.write("### 💬 Chat with AI Product Analyst")
    user_q = st.text_input(
        "Ask ProductPulse AI (e.g. 'Why is revenue dropping on Android?', 'Which features have poor Day 7 retention?')",
        placeholder="Type a product analytics query..."
    )
    
    if st.button("🚀 Ask AI Product Analyst"):
        with st.spinner("ProductPulse AI is compiling metrics and performing inference..."):
            db = SessionLocal()
            ai_report = generate_ai_report(db, user_query=user_q, api_key=gemini_key)
            db.close()
        st.markdown(ai_report)

# ==================== TAB: EXECUTIVE REPORTS ====================
with tab_report:
    st.subheader("Weekly Executive Summary Reports")
    st.markdown("Generate and download professional, publication-quality PDF executive reports containing KPIs, funnels, and alert diagnostics.")
    
    if st.button("📄 Generate Executive Report PDF"):
        with st.spinner("Compiling database tables and constructing PDF document..."):
            # Create a temporary file path
            temp_dir = tempfile.gettempdir()
            filename = f"ProductPulse_Weekly_Report_{datetime.now().strftime('%Y%m%d')}.pdf"
            pdf_path = os.path.join(temp_dir, filename)
            
            db = SessionLocal()
            generate_weekly_report_pdf(db, pdf_path)
            db.close()
            
            # Read generated PDF bytes
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()
                
        st.success("Report successfully generated!")
        st.download_button(
            label="⬇️ Download Executive Report PDF",
            data=pdf_bytes,
            file_name=filename,
            mime="application/pdf"
        )
