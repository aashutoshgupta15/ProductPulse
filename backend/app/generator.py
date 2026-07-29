import random
from datetime import datetime, timedelta
import uuid
from sqlalchemy.orm import Session
from .database import engine, SessionLocal, Event as DBEvent, init_db

# Configuration
NUM_USERS = 250
DAYS_OF_HISTORY = 30

# User attributes
DEVICES = ["Desktop", "iOS", "Android"]
COUNTRIES = ["US", "GB", "CA", "DE", "FR", "JP", "IN"]
BROWSERS = ["Chrome", "Safari", "Firefox", "Edge"]
PLANS = ["Free", "Pro", "Enterprise"]
FEATURES = ["Search", "Share", "Comment", "Like", "Bookmark", "Watch Video", "Invite Friend", "Support Ticket"]

# Funnel definitions
FUNNEL_EVENTS = [
    "Landing",
    "Signup",
    "Email Verification",
    "First Login",
    "Subscription",
    "Purchase"
]

def generate_mock_data():
    print("Initializing Database...")
    init_db()
    db: Session = SessionLocal()
    
    print("Clearing old events if any...")
    db.query(DBEvent).delete()
    db.commit()

    print(f"Generating analytics data for {NUM_USERS} users over {DAYS_OF_HISTORY} days...")
    
    current_time = datetime.utcnow()
    start_date = current_time - timedelta(days=DAYS_OF_HISTORY)
    
    events_to_insert = []
    
    # Assign users to cohorts (signup dates spread across the 30 days)
    # We will also assign users to A/B test groups
    users = []
    for i in range(NUM_USERS):
        user_id = f"usr_{10000 + i}"
        
        # User characteristics
        device = random.choices(DEVICES, weights=[0.4, 0.35, 0.25])[0]
        country = random.choices(COUNTRIES, weights=[0.4, 0.15, 0.1, 0.1, 0.1, 0.08, 0.07])[0]
        browser = "Safari" if device in ["iOS", "Mac"] else random.choices(BROWSERS, weights=[0.6, 0.2, 0.1, 0.1])[0]
        plan = random.choices(PLANS, weights=[0.7, 0.2, 0.1])[0]
        
        # Cohort assignment (earlier signups vs later signups)
        # This will create distinct weekly cohort groups
        signup_offset_days = random.randint(0, DAYS_OF_HISTORY - 2)
        signup_date = start_date + timedelta(days=signup_offset_days)
        
        # A/B Test Group assignment: Control vs Treatment (e.g. for checkout redesign)
        ab_group = random.choice(["control", "treatment"])
        
        # Churn profile: Some users are high risk, others low risk
        # Churn behavior correlates with: plan type, device type (e.g. Android bug on version 3.2), and support tickets
        is_churner = random.choices([True, False], weights=[0.25, 0.75])[0]
        if plan == "Enterprise":
            is_churner = random.choices([True, False], weights=[0.05, 0.95])[0]
        elif plan == "Pro":
            is_churner = random.choices([True, False], weights=[0.15, 0.85])[0]
            
        # Android bug correlation for churn/drop-off
        has_android_checkout_issue = (device == "Android" and random.random() < 0.35)
        
        users.append({
            "id": user_id,
            "device": device,
            "country": country,
            "browser": browser,
            "plan": plan,
            "signup_date": signup_date,
            "ab_group": ab_group,
            "is_churner": is_churner,
            "has_android_checkout_issue": has_android_checkout_issue
        })

    # Generate events for each user based on their profile
    for u in users:
        # 1. Funnel Journey
        signup_date = u["signup_date"]
        
        # A user's session flow
        session_id = str(uuid.uuid4())
        
        # Step 1: Landing
        events_to_insert.append(DBEvent(
            user_id=u["id"],
            event_name="Landing",
            timestamp=signup_date,
            device=u["device"],
            country=u["country"],
            session_id=session_id,
            screen="Landing Page",
            browser=u["browser"],
            feature="Home",
            plan=u["plan"],
            revenue=0.0,
            properties={"ab_test_group": u["ab_group"]}
        ))
        
        # Step 2: Signup (85% conversion)
        if random.random() < 0.85:
            signup_time = signup_date + timedelta(minutes=random.randint(1, 10))
            events_to_insert.append(DBEvent(
                user_id=u["id"],
                event_name="Signup",
                timestamp=signup_time,
                device=u["device"],
                country=u["country"],
                session_id=session_id,
                screen="Registration Page",
                browser=u["browser"],
                feature="Onboarding",
                plan=u["plan"],
                revenue=0.0,
                properties={"ab_test_group": u["ab_group"]}
            ))
            
            # Step 3: Email Verification (75% conversion from Signup)
            if random.random() < 0.75:
                verify_time = signup_time + timedelta(minutes=random.randint(2, 30))
                events_to_insert.append(DBEvent(
                    user_id=u["id"],
                    event_name="Email Verification",
                    timestamp=verify_time,
                    device=u["device"],
                    country=u["country"],
                    session_id=session_id,
                    screen="Verification Successful",
                    browser=u["browser"],
                    feature="Onboarding",
                    plan=u["plan"],
                    revenue=0.0,
                    properties={"ab_test_group": u["ab_group"]}
                ))
                
                # Step 4: First Login (90% conversion from Verification)
                if random.random() < 0.90:
                    login_time = verify_time + timedelta(minutes=random.randint(1, 5))
                    events_to_insert.append(DBEvent(
                        user_id=u["id"],
                        event_name="First Login",
                        timestamp=login_time,
                        device=u["device"],
                        country=u["country"],
                        session_id=session_id,
                        screen="Dashboard Home",
                        browser=u["browser"],
                        feature="Authentication",
                        plan=u["plan"],
                        revenue=0.0,
                        properties={"ab_test_group": u["ab_group"]}
                    ))
                    
                    # Track feature adoption on the first day
                    num_initial_actions = random.randint(3, 8)
                    action_time = login_time
                    for _ in range(num_initial_actions):
                        action_time += timedelta(minutes=random.randint(1, 15))
                        feature_name = random.choice(FEATURES[:-1]) # exclude support ticket initially
                        events_to_insert.append(DBEvent(
                            user_id=u["id"],
                            event_name=feature_name,
                            timestamp=action_time,
                            device=u["device"],
                            country=u["country"],
                            session_id=session_id,
                            screen=f"{feature_name} Panel",
                            browser=u["browser"],
                            feature=feature_name,
                            plan=u["plan"],
                            revenue=0.0,
                            properties={"ab_test_group": u["ab_group"]}
                        ))

                    # Step 5: Subscription (Upgrading Plan)
                    # Let's say Pro/Enterprise users track a Subscription event
                    has_subscribed = u["plan"] in ["Pro", "Enterprise"]
                    if has_subscribed:
                        sub_time = login_time + timedelta(hours=random.randint(1, 48))
                        # Make sure subscription time doesn't exceed current time
                        if sub_time < current_time:
                            events_to_insert.append(DBEvent(
                                user_id=u["id"],
                                event_name="Subscription",
                                timestamp=sub_time,
                                device=u["device"],
                                country=u["country"],
                                session_id=session_id,
                                screen="Pricing Table",
                                browser=u["browser"],
                                feature="Subscription",
                                plan=u["plan"],
                                revenue=19.99 if u["plan"] == "Pro" else 99.99,
                                properties={"ab_test_group": u["ab_group"], "billing_interval": "monthly"}
                            ))

                            # Step 6: Purchase (Ecommerce transaction)
                            # A/B Test Group conversion rates:
                            # Let's create an uplift in the treatment group for purchases!
                            # Also, Android users in version 3.2 have an 18% lower conversion rate if u["has_android_checkout_issue"] is True
                            purchase_prob = 0.25 if u["ab_group"] == "control" else 0.38
                            if u["has_android_checkout_issue"]:
                                purchase_prob = max(0.02, purchase_prob - 0.18)
                                
                            if random.random() < purchase_prob:
                                purchase_time = sub_time + timedelta(days=random.randint(1, 5))
                                if purchase_time < current_time:
                                    rev = random.choices([29.99, 49.99, 99.99, 149.99], weights=[0.4, 0.3, 0.2, 0.1])[0]
                                    events_to_insert.append(DBEvent(
                                        user_id=u["id"],
                                        event_name="Purchase",
                                        timestamp=purchase_time,
                                        device=u["device"],
                                        country=u["country"],
                                        session_id=str(uuid.uuid4()),
                                        screen="Checkout Complete",
                                        browser=u["browser"],
                                        feature="Checkout",
                                        plan=u["plan"],
                                        revenue=rev,
                                        properties={
                                            "ab_test_group": u["ab_group"],
                                            "app_version": "3.2" if u["has_android_checkout_issue"] else "3.1",
                                            "checkout_duration_sec": random.randint(45, 180)
                                        }
                                    ))

        # 2. Subsequent Sessions (Retention & Cohorts & Churn simulation)
        # If the user is NOT a churner, they will return multiple times.
        # If they are a churner, their activity drops off after a few days.
        total_active_days = random.randint(1, 5) if u["is_churner"] else random.randint(8, 25)
        
        # Calculate active days spread between signup_date and current_time
        available_days = (current_time - signup_date).days
        if available_days >= 1:
            sample_size = min(total_active_days, available_days)
            active_offsets = sorted(random.sample(range(1, available_days + 1), sample_size))
        else:
            active_offsets = []
        
        for offset in active_offsets:
            session_date = signup_date + timedelta(days=offset)
            if session_date > current_time:
                continue
                
            # Create a session
            sess_id = str(uuid.uuid4())
            num_session_events = random.randint(2, 10)
            
            # Start session
            events_to_insert.append(DBEvent(
                user_id=u["id"],
                event_name="Login",
                timestamp=session_date,
                device=u["device"],
                country=u["country"],
                session_id=sess_id,
                screen="Login Screen",
                browser=u["browser"],
                feature="Authentication",
                plan=u["plan"],
                revenue=0.0,
                properties={"ab_test_group": u["ab_group"]}
            ))
            
            # Feature interactions in session
            sess_time = session_date
            for _ in range(num_session_events - 2):
                sess_time += timedelta(minutes=random.randint(1, 10))
                # Churners might create support tickets
                if u["is_churner"] and random.random() < 0.15:
                    feat = "Support Ticket"
                else:
                    feat = random.choice(FEATURES[:-1])
                    
                events_to_insert.append(DBEvent(
                    user_id=u["id"],
                    event_name=feat,
                    timestamp=sess_time,
                    device=u["device"],
                    country=u["country"],
                    session_id=sess_id,
                    screen=f"{feat} page",
                    browser=u["browser"],
                    feature=feat,
                    plan=u["plan"],
                    revenue=0.0,
                    properties={"ab_test_group": u["ab_group"]}
                ))
            
            # End session
            events_to_insert.append(DBEvent(
                user_id=u["id"],
                event_name="Logout",
                timestamp=sess_time + timedelta(minutes=2),
                device=u["device"],
                country=u["country"],
                session_id=sess_id,
                screen="Logout Redirect",
                browser=u["browser"],
                feature="Authentication",
                plan=u["plan"],
                revenue=0.0,
                properties={"ab_test_group": u["ab_group"]}
            ))

            # Occasional purchase events for active non-churners
            if not u["is_churner"] and random.random() < 0.15:
                # Purchase probability influenced by A/B test
                purchase_prob = 0.20 if u["ab_group"] == "control" else 0.35
                if u["has_android_checkout_issue"]:
                    purchase_prob = max(0.01, purchase_prob - 0.18)
                    
                if random.random() < purchase_prob:
                    purchase_time = sess_time + timedelta(minutes=random.randint(5, 20))
                    rev = random.choices([19.99, 49.99, 99.99], weights=[0.5, 0.4, 0.1])[0]
                    events_to_insert.append(DBEvent(
                        user_id=u["id"],
                        event_name="Purchase",
                        timestamp=purchase_time,
                        device=u["device"],
                        country=u["country"],
                        session_id=sess_id,
                        screen="Checkout Complete",
                        browser=u["browser"],
                        feature="Checkout",
                        plan=u["plan"],
                        revenue=rev,
                        properties={
                            "ab_test_group": u["ab_group"],
                            "app_version": "3.2" if u["has_android_checkout_issue"] else "3.1",
                            "checkout_duration_sec": random.randint(45, 180)
                        }
                    ))

    # Batch insert events to DB
    print(f"Saving {len(events_to_insert)} events to database...")
    db.add_all(events_to_insert)
    db.commit()
    
    # Verify count
    count = db.query(DBEvent).count()
    print(f"Success! Tracked {count} total events in the database.")
    
    db.close()

if __name__ == "__main__":
    generate_mock_data()
