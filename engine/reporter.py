import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from sqlalchemy.orm import Session

from .metrics import load_events_df, calculate_active_users, calculate_revenue_metrics
from .funnel import calculate_funnel
from .ai_analyst import run_diagnostic_rules

def generate_weekly_report_pdf(db: Session, output_path: str) -> str:
    """Generates a professional weekly PDF report summarizing product health metrics."""
    df = load_events_df(db)
    
    # 1. Fetch metrics & engine computations
    kpis = calculate_active_users(df)
    rev_metrics = calculate_revenue_metrics(df)
    
    funnel_steps = ["Landing", "Signup", "Email Verification", "First Login", "Subscription", "Purchase"]
    funnel_df, funnel_summary = calculate_funnel(df, funnel_steps)
    
    diagnostics = run_diagnostic_rules(df)
    
    # 2. Setup ReportLab PDF Document
    doc = SimpleDocTemplate(
        output_path, 
        pagesize=letter,
        rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36
    )
    
    # Custom Palette
    PRIMARY_COLOR = colors.HexColor("#1A365D")  # Deep Navy Blue
    SECONDARY_COLOR = colors.HexColor("#2B6CB0") # Slate Blue
    ACCENT_COLOR = colors.HexColor("#C53030")    # Soft Red
    BG_LIGHT = colors.HexColor("#F7FAFC")        # Soft off-white
    BORDER_COLOR = colors.HexColor("#E2E8F0")    # Gray
    
    # Styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=PRIMARY_COLOR
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#718096")
    )
    
    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=PRIMARY_COLOR,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#2D3748")
    )
    
    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=12,
        textColor=colors.white
    )
    
    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=11,
        textColor=colors.HexColor("#2D3748")
    )
    
    risk_title_style = ParagraphStyle(
        'RiskTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=12,
        textColor=ACCENT_COLOR
    )

    story = []
    
    # Header Banner
    story.append(Paragraph("ProductPulse — Executive Weekly Report", title_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Scope: Last 30 Days Product Activity", subtitle_style))
    story.append(Spacer(1, 10))
    
    # Horizontal line
    divider = Table([[""]], colWidths=[540])
    divider.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 1.5, PRIMARY_COLOR),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(divider)
    story.append(Spacer(1, 12))
    
    # Section 1: Key Metrics Scorecard Table
    story.append(Paragraph("I. Executive KPI Scorecard", h1_style))
    
    kpi_data = [
        [
            Paragraph("DAU", table_header_style), 
            Paragraph("MAU", table_header_style), 
            Paragraph("Stickiness", table_header_style), 
            Paragraph("Total Revenue", table_header_style), 
            Paragraph("Avg Order Value", table_header_style), 
            Paragraph("Conversion Rate", table_header_style)
        ],
        [
            Paragraph(f"{kpis['dau']:,}", table_cell_style),
            Paragraph(f"{kpis['mau']:,}", table_cell_style),
            Paragraph(f"{kpis['stickiness']}%", table_cell_style),
            Paragraph(f"${rev_metrics['total_revenue']:,}", table_cell_style),
            Paragraph(f"${rev_metrics['average_order_value']:,}", table_cell_style),
            Paragraph(f"{rev_metrics['conversion_rate']}%", table_cell_style)
        ]
    ]
    
    kpi_table = Table(kpi_data, colWidths=[90, 90, 90, 90, 90, 90])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PRIMARY_COLOR),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('GRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('BACKGROUND', (0,1), (-1,1), BG_LIGHT),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 14))
    
    # Section 2: Conversion Funnel Analysis
    story.append(Paragraph("II. Conversion Funnel Status", h1_style))
    
    funnel_header = [
        Paragraph("Step", table_header_style),
        Paragraph("Metric Name", table_header_style),
        Paragraph("Active Users", table_header_style),
        Paragraph("Conversion %", table_header_style),
        Paragraph("Drop-offs", table_header_style),
        Paragraph("Drop-off %", table_header_style)
    ]
    
    funnel_table_data = [funnel_header]
    for _, row in funnel_df.iterrows():
        funnel_table_data.append([
            Paragraph(str(row["step_index"]), table_cell_style),
            Paragraph(str(row["step_name"]), table_cell_style),
            Paragraph(f"{row['user_count']:,}", table_cell_style),
            Paragraph(f"{row['conversion_rate']}%", table_cell_style),
            Paragraph(f"{row['drop_off_count']:,}", table_cell_style),
            Paragraph(f"{row['drop_off_rate']}%", table_cell_style)
        ])
        
    funnel_table = Table(funnel_table_data, colWidths=[40, 160, 85, 85, 85, 85])
    funnel_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), SECONDARY_COLOR),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('GRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, BG_LIGHT])
    ]))
    story.append(funnel_table)
    story.append(Spacer(1, 14))
    
    # Section 3: Diagnostic Risks & Anomalies
    story.append(Paragraph("III. AI & Statistical Diagnostics (Critical Alerts)", h1_style))
    
    if diagnostics:
        for alert in diagnostics:
            alert_header = f"[{alert['category']} - {alert['severity']} Risk] {alert['title']}"
            story.append(Paragraph(alert_header, risk_title_style))
            story.append(Spacer(1, 2))
            story.append(Paragraph(alert['description'], body_style))
            story.append(Spacer(1, 6))
    else:
        story.append(Paragraph("✅ All diagnostics are normal. No major user anomalies or conversion bottlenecks detected.", body_style))
        
    story.append(Spacer(1, 12))
    
    # Section 4: Strategic Recommendations & Next Experiments
    story.append(Paragraph("IV. Recommendations & Proposed Growth Experiments", h1_style))
    
    recs = [
        "1. <b>Resolve Android App Version 3.2 Bug:</b> If Android checkout conversions show drops (identified in diagnostics), deploy a patch to resolve the Javascript execution crash in the checkout web view.",
        "2. <b>Optimize Funnel Onboarding:</b> Address drop-offs between Signup and Email Verification by implementing in-app verification hooks, minimizing email bounce latency, or allowing temporary guest access.",
        "3. <b>Engage Day 7 Feature Churners:</b> Target users showing high Day 1 adoption of key features but poor Day 7 retention by scheduling behavioral triggers, onboarding tooltip guides, or lifecycle emails.",
        "4. <b>Increase Revenue AOV:</b> Launch a cart recommendation A/B test presenting bundle recommendations to treatment groups during checkout. Evaluate statistically via the ProductPulse Experimentation Engine."
    ]
    
    for r in recs:
        story.append(Paragraph(r, body_style))
        story.append(Spacer(1, 4))
        
    # Build Document
    doc.build(story)
    return output_path
