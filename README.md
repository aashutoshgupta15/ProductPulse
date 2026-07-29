# 📊 ProductPulse

An End-to-End Product Analytics, Experimentation & Machine Learning Platform designed for product teams to track user behavior, analyze funnels, forecast churn, run A/B experiments, and generate automated AI diagnostic reports.

> **Portfolio Showcase:** This platform implements a lightweight, integrated version of **Mixpanel** (event tracking), **Amplitude** (cohorts and funnels), **Looker** (interactive dashboards), and a **Data Science Workspace** (ML churn forecasting and statistical A/B testing engines).

---

## 🛠️ Tech Stack & Architecture

ProductPulse is built with a highly decoupled, modular architecture designed for low-latency writes and flexible analytics queries.

```
       [ Client SDK / Event Generator ]
                       │
                       ▼ HTTP POST (Batch/Single)
              [ FastAPI Backend ]
                       │
                       ▼ SQLAlchemy ORM
          [ SQLite / PostgreSQL Warehouse ]
                       │
       ┌───────────────┴───────────────┐
       ▼                               ▼
[ Streamlit App ] ◄─────────── [ Analytics Engines ]
  (UI & Charts)                 - Metrics Calculator (Pandas/SQL)
                                - Sequential Funnel Tracker
                                - Cohort Retention Matrix
                                - Churn Predictor (RandomForest ML)
                                - RFM Customer Segmenter
                                - A/B Test Engine (Z-test Stat)
                                - AI Product Analyst & Reporter
```

*   **Backend:** Python 3.9+, FastAPI (high-performance event tracking API)
*   **Database:** PostgreSQL (with automatic SQLite fallback for zero-config local setup)
*   **Data Processing:** Pandas, NumPy (vectorized computations for cohort and funnel transformations)
*   **Machine Learning:** Scikit-Learn (Random Forest classification for churn forecasting)
*   **Visualization:** Plotly (dynamic charts, conversion funnels, and retention heatmaps)
*   **Interface:** Streamlit (clean SaaS UI styling with glassmorphism KPI grids)
*   **AI Integration:** Gemini 1.5 (generates narrative diagnostics from telemetry data)
*   **Reporting:** ReportLab (constructs print-ready weekly executive summaries)
*   **Deployment:** Docker, Docker Compose

---

## 🚀 Engine Modules Deep Dive

### 1. Event Tracking SDK & API (Module 1)
FastAPI handles event telemetry writes via a validated pipeline. 
*   **Endpoints:** `POST /api/track` (individual event payload ingestion) and `/api/track/batch` (high-throughput batch updates).
*   **Data Schema:** Schema captures `user_id`, `event_name`, `timestamp`, `device`, `country`, `session_id`, `screen`, `browser`, `feature`, `plan`, `revenue`, and a custom `properties` JSON field for extension.
*   **SDK Client:** The built-in `ProductPulseSDK` handles client-side caching and batch flushing to optimize network overhead.

### 2. Product Metrics Engine (Module 2)
The metrics engine transforms raw event data into essential product KPIs:
*   **DAU/WAU/MAU & Stickiness:** Calculates rolling unique active users over 1, 7, and 30-day windows. The ratio of `DAU/MAU` defines product stickiness.
*   **Session Duration:** Groups events by `session_id` to evaluate differences between the first and last transaction timestamps, filtering out single-click sessions.
*   **Growth Classification:** Dynamically flags users as *New* (first event in last 7 days), *Active*, or *Returning* (active historically).

### 3. Sequential Funnel Analytics (Module 3)
Tracks conversions across multi-stage customer journeys: `Landing` ➔ `Signup` ➔ `Email Verification` ➔ `First Login` ➔ `Subscription` ➔ `Purchase`.
*   **Sequential Logic:** The engine enforces a chronological threshold: step \(i\) is counted only if it occurs at or after the timestamp of step \(i-1\) for that specific user.
*   **Analytics:** Automatically identifies the step with the highest drop-off rate as the product bottleneck and computes the average duration between steps.

### 4. Cohort Retention Heatmap (Module 4)
Builds weekly and monthly user cohort retention matrices:
*   Users are grouped into signup cohorts based on their earliest event date.
*   The engine calculates the proportion of users returning in subsequent weeks/months (Period 0, 1, 2, 3, etc.).
*   Results are rendered as a custom color-graded Plotly Heatmap.

### 5. ML Churn Prediction Engine (Module 5)
Predicts user churn before it happens using supervised machine learning:
*   **Feature Engineering:** Extracts features per user: `inactive_days` (recency), `session_count` (frequency), `session_duration_avg`, `total_purchases`, `revenue_sum` (monetary), `feature_usage_count` (engagement), and `support_tickets`.
*   **Model:** Trains a Scikit-Learn `RandomForestClassifier` (achieving ~98% accuracy on standard mock data).
*   **Outputs:** Predicts the probability of churn for active users and categorizes them: **High Risk** (\(\ge 70\%\)), **Medium Risk** (\(30\%\text{--}70\%\)), and **Low Risk** (\(<30\%\)).
*   **Feature Importance:** Calculates model feature importances to show PMs the primary drivers of churn.

### 6. Behavioral Customer Segmentation (Module 6)
An RFM (Recency, Frequency, Monetary) classifier that profiles users into actionable marketing segments:
*   👑 **Whales:** Top 10% highest revenue contributors.
*   ⚡ **Power Users:** High frequency (\(\ge 10\) sessions) and engagement (\(\ge 15\) feature actions) on premium plans.
*   👥 **Loyal Users:** Recurring active users over multiple periods.
*   🌱 **New Users:** Active only within the last 7 days.
*   🚨 **Churn Risk:** High-risk users flagged by the machine learning model.
*   💤 **Dormant Users:** Users inactive for 14+ days.

### 7. Statistical A/B Testing Engine (Module 7)
Evaluates product experiments (e.g. control group vs. checkout redesign treatment group):
*   **Relative Uplift:** Calculates the conversion rate change: \(\frac{p_t - p_c}{p_c} \times 100\).
*   **Z-Test For Proportions:** Computes Z-score and two-tailed p-value to determine if the conversion change is statistically significant at \(\alpha = 0.05\):
    $$Z = \frac{p_t - p_c}{\sqrt{P(1-P)(\frac{1}{n_c} + \frac{1}{n_t})}}$$
    where \(P\) is the pooled proportion.
*   **Confidence Intervals:** Computes the 95% Confidence Interval for the difference in conversion rates.
*   **Decision Engine:** Generates clear instructions: `Ship` (significant positive uplift), `Don't Ship` (significant negative drop), or `Keep Running` (inconclusive).

### 8. AI Product Analyst (Module 9)
A hybrid diagnostic system demonstrating applied AI:
*   **Deterministic Diagnostic Rule-Engine:** Programmatically scans database tables for structural anomalies. For example:
    *   *Android Bug Detection:* Flagging if Android users' checkout conversion rate drops by \(\ge 10\%\) relative to iOS/Desktop.
    *   *Feature Drop-off:* Detecting features with high Day 1 adoption but low recurring usage (Day 7+).
*   **Generative AI Expansion:** Sends compiled KPI metrics and rule warnings to Gemini 1.5, which generates narrative summaries, root-cause analyses, and actionable recommendations.

### 9. Executive PDF Reporter (Module 10)
Generates weekly summary reports using ReportLab.
*   Translates core metrics, funnel steps, churn watchlist numbers, and diagnostic alerts into a publication-quality PDF.
*   Includes professional spacing, colored tables, and clear visual hierarchy.

---

## 📂 Codebase Structure

```
ProductPulse/
├── requirements.txt           # Python dependencies
├── docker-compose.yml         # Local orchestration (Postgres/API/Streamlit)
├── backend/
│   ├── Dockerfile
│   └── app/
│       ├── main.py            # FastAPI Application & Event Ingestion API
│       ├── database.py        # SQLAlchemy Models & Connection
│       ├── schemas.py         # Pydantic schemas
│       ├── sdk.py             # Client SDK class wrapper
│       └── generator.py       # Seeds DB with 17,300+ events across 30 days
├── engine/
│   ├── metrics.py             # DAU/WAU/MAU, Stickiness, Sessions
│   ├── funnel.py              # Sequence conversion calculations
│   ├── cohorts.py             # Cohort retention matrices
│   ├── churn.py               # ML classifier training and risk watchlists
│   ├── segments.py            # RFM customer segmentation rules
│   ├── ab_testing.py          # Z-test hypothesis statistical computations
│   ├── ai_analyst.py          # Programmatic diagnostics & Gemini summaries
│   └── reporter.py            # Weekly executive PDF report builder
└── frontend/
    ├── Dockerfile
    └── app.py                 # Premium Multi-tab Streamlit dashboard
```

---

## ⚡ Quick Start & Verification

### 1. Requirements & Setup
Make sure Python 3.9+ and pip are installed. Run the following command in your terminal to set up the project:

```bash
# Clone or navigate to the directory
cd ProductPulse

# Initialize virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
```

### 2. Seed Database
Run the generator script to create the sqlite database and seed it with 17,000+ realistic events spanning the past 30 days:
```bash
python3 -m backend.app.generator
```

### 3. Run Verification Tests
Verify that all metrics, ML classifiers, Z-tests, and PDF builders execute correctly and match mathematical baselines:
```bash
python3 verify_engines.py
```

### 4. Start the Application
Run both servers in separate terminal windows (ensure your virtual environment is active in both):

```bash
# Term 1: Start FastAPI Tracking backend (Port 8000)
uvicorn backend.app.main:app --reload --port 8000

# Term 2: Start Streamlit Dashboard (Port 8501)
streamlit run frontend/app.py
```

Open `http://localhost:8501` to view the ProductPulse Dashboard.

---

## 🐳 Docker Deployment

To run the full stack (PostgreSQL database, FastAPI backend, and Streamlit frontend) inside containerized environments:

```bash
docker-compose up --build
```
*   **FastAPI API Swagger Docs:** `http://localhost:8000/docs`
*   **Streamlit UI Dashboard:** `http://localhost:8501`
*   **PostgreSQL Port:** `5432`
