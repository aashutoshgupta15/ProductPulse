import os
import sys
from backend.app.database import SessionLocal, init_db, Event as DBEvent

# Add current path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from engine.metrics import load_events_df, calculate_active_users, calculate_revenue_metrics, calculate_session_metrics
from engine.funnel import calculate_funnel
from engine.cohorts import calculate_cohort_retention
from engine.churn import predict_user_churn_risk, train_churn_model
from engine.segments import segment_customers, get_segment_summary
from engine.ab_testing import analyze_ab_test
from engine.ai_analyst import run_diagnostic_rules
from engine.reporter import generate_weekly_report_pdf

def test_engines():
    print("----------------------------------------")
    print("ProductPulse Engines Verification Test")
    print("----------------------------------------")
    
    db = SessionLocal()
    
    # Check DB count
    count = db.query(DBEvent).count()
    print(f"[1/8] Database status: Connected. Event count = {count}")
    assert count > 0, "DB is empty. Run generator first!"
    
    # 2. Check Metrics
    df = load_events_df(db)
    print(f"      Loaded DataFrame with shape: {df.shape}")
    kpis = calculate_active_users(df)
    rev = calculate_revenue_metrics(df)
    sess = calculate_session_metrics(df)
    print(f"[2/8] Metrics calculated successfully:")
    print(f"      DAU: {kpis['dau']} | MAU: {kpis['mau']} | Stickiness: {kpis['stickiness']}%")
    print(f"      Revenue: ${rev['total_revenue']} | AOV: ${rev['average_order_value']} | Conv: {rev['conversion_rate']}%")
    print(f"      Avg Session Duration: {sess['avg_session_length_min']} min")
    
    # 3. Check Funnel
    funnel_steps = ["Landing", "Signup", "Email Verification", "First Login", "Subscription", "Purchase"]
    funnel_df, funnel_summary = calculate_funnel(df, funnel_steps)
    print(f"[3/8] Funnel calculations succeeded:")
    print(f"      Overall funnel conversion rate: {funnel_summary['overall_conversion']}%")
    if funnel_summary["bottleneck"]:
        print(f"      Bottleneck: {funnel_summary['bottleneck']['step_name']} (Drop-off: {funnel_summary['bottleneck']['drop_off_rate']}%)")
    
    # 4. Check Cohorts
    cohorts_df = calculate_cohort_retention(df, cohort_type="weekly")
    print(f"[4/8] Cohorts calculated successfully. Shape: {cohorts_df.shape}")
    
    # 5. Check Churn Prediction (ML model)
    churn_df = predict_user_churn_risk(db)
    print(f"[5/8] Churn prediction engine completed successfully. Shape: {churn_df.shape}")
    high_risk_count = len(churn_df[churn_df["risk_level"] == "High Risk"])
    print(f"      Predicted High Churn Risk users: {high_risk_count}")
    
    # 6. Check Segmentation
    seg_df = segment_customers(db)
    summary_df = get_segment_summary(seg_df)
    print(f"[6/8] Customer Segmentation rule-engine succeeded. Shape: {summary_df.shape}")
    for _, row in summary_df.iterrows():
        print(f"      Segment: {row['segment']} | Count: {row['count']} ({row['percentage']}%)")
        
    # 7. Check A/B testing
    ab_stats = analyze_ab_test(db)
    print(f"[7/8] A/B Testing stat calculation complete:")
    print(f"      Metric: {ab_stats['metric_name']}")
    print(f"      Control conversion: {ab_stats['p_control']}% vs Treatment: {ab_stats['p_treatment']}%")
    print(f"      Uplift: {ab_stats['uplift']}% | Significant: {ab_stats['significant']}")
    print(f"      Recommendation: {ab_stats['recommendation']}")
    
    # 8. Check PDF reporter
    pdf_path = "test_weekly_report.pdf"
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    generate_weekly_report_pdf(db, pdf_path)
    print(f"[8/8] Executive PDF Summary Report generated: {pdf_path}")
    assert os.path.exists(pdf_path), "PDF was not written!"
    print(f"      PDF size: {os.path.getsize(pdf_path)} bytes")
    os.remove(pdf_path) # Clean up
    
    db.close()
    print("----------------------------------------")
    print("✅ All engine modules verified successfully!")
    print("----------------------------------------")

if __name__ == "__main__":
    test_engines()
