import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests

GRAPH_VERSION = "v25.0"
PAGE_ID = os.environ["FB_PAGE_ID"]
ACCESS_TOKEN = os.environ["FB_ACCESS_TOKEN"]

DATA_DIR = Path("data")
DOCS_DIR = Path("docs")
HISTORY_FILE = DATA_DIR / "history.json"
REPORT_FILE = DOCS_DIR / "latest_report.json"

DATA_DIR.mkdir(exist_ok=True)
DOCS_DIR.mkdir(exist_ok=True)


def graph_get(endpoint: str, params: dict | None = None) -> dict:
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{endpoint}"
    query = {"access_token": ACCESS_TOKEN}
    if params:
        query.update(params)
    resp = requests.get(url, params=query, timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_page_snapshot() -> dict:
    # 1. Core Page info (using current followers_count instead of deprecated fan_count)
    page_info = graph_get(
        PAGE_ID,
        {"fields": "name,followers_count,talking_about_count"},
    )

    # 2. Page Insights using non-deprecated 2026 metrics
    unique_viewers_28d = 0
    page_follows = page_info.get("followers_count", 0)
    try:
        insights = graph_get(
            f"{PAGE_ID}/insights",
            {
                "metric": "page_follows,page_total_media_view_unique",
                "period": "days_28",
            },
        )
        for item in insights.get("data", []):
            name = item.get("name")
            values = item.get("values", [])
            latest_val = values[-1].get("value", 0) if values else 0
            if name == "page_total_media_view_unique":
                unique_viewers_28d = int(latest_val or 0)
            elif name == "page_follows" and latest_val:
                page_follows = int(latest_val)
    except requests.HTTPError as e:
        print(f"Warning: Page insights partially unavailable (common on new pages): {e}")

    # 3. Recent Posts (last 25 posts) to measure engagement & content cadence
    posts_resp = graph_get(
        f"{PAGE_ID}/posts",
        {
            "fields": "id,created_time,message,shares,reactions.summary(true),comments.summary(true)",
            "limit": 25,
        },
    )
    posts = posts_resp.get("data", [])

    total_reactions = 0
    total_comments = 0
    total_shares = 0
    for p in posts:
        total_reactions += p.get("reactions", {}).get("summary", {}).get("total_count", 0)
        total_comments += p.get("comments", {}).get("summary", {}).get("total_count", 0)
        total_shares += p.get("shares", {}).get("count", 0)

    total_interactions = total_reactions + total_comments + total_shares
    post_count = len(posts)
    avg_engagement_per_post = round(total_interactions / post_count, 2) if post_count else 0.0
    engagement_rate = (
        round((avg_engagement_per_post / page_follows) * 100, 2)
        if page_follows > 0
        else 0.0
    )

    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "page_name": page_info.get("name", "Facebook Page"),
        "followers": page_follows,
        "unique_viewers_28d": unique_viewers_28d,
        "recent_posts_analyzed": post_count,
        "total_interactions_recent": total_interactions,
        "reactions": total_reactions,
        "comments": total_comments,
        "shares": total_shares,
        "avg_engagement_per_post": avg_engagement_per_post,
        "engagement_rate_pct": engagement_rate,
    }


def evaluate_progress_and_monetization(history: list[dict], today: dict) -> dict:
    # Progress vs Loss calculations (comparing today vs 7 days ago and 30 days ago)
    prev_7d = history[-8] if len(history) >= 8 else history[0]
    prev_30d = history[-31] if len(history) >= 31 else history[0]

    follower_delta_7d = today["followers"] - prev_7d["followers"]
    follower_delta_30d = today["followers"] - prev_30d["followers"]
    viewer_delta_7d = today["unique_viewers_28d"] - prev_7d["unique_viewers_28d"]

    if follower_delta_7d > 0 and viewer_delta_7d >= 0:
        status = "GROWING"
    elif follower_delta_7d < 0 or viewer_delta_7d < 0:
        status = "LOSING MOMENTUM"
    else:
        status = "FLAT / EARLY STAGE"

    # Days tracked (Meta requires >= 30 days established presence for monetization)
    days_tracked = len(history)
    followers = today["followers"]
    monthly_views = today["unique_viewers_28d"]
    interactions = today["total_interactions_recent"]

    # Monetization Eligibility Checks (2026 Meta thresholds)
    stars_ready = followers >= 500 and days_tracked >= 30
    subscriptions_ready = (followers >= 10000) and (interactions >= 50000)

    # Readiness Score (0 - 100) for Facebook Content Monetization & Sponsorships
    score = 0
    score += min(30, int((followers / 10000) * 30))              # Audience scale (up to 30 pts)
    score += min(30, int((monthly_views / 100000) * 30))         # View velocity (up to 30 pts)
    score += min(25, int((today["engagement_rate_pct"] / 5) * 25))  # Engagement quality (up to 25 pts)
    score += 15 if today["recent_posts_analyzed"] >= 15 else int((today["recent_posts_analyzed"] / 15) * 15)

    # Income Projections (USD / Month)
    # Assumes ~65% of unique media views qualify under Meta Content Monetization
    est_qualified_views = int(monthly_views * 0.65)
    # Conservative ($0.50 RPM) to Strong Niche/Diaspora ($2.50 RPM)
    ad_rev_low = round((est_qualified_views / 1000) * 0.50, 2)
    ad_rev_high = round((est_qualified_views / 1000) * 2.50, 2)

    # Direct Sponsorship / Affiliate potential for specialized tech/cybersecurity niche
    # Typically viable once >2,500 followers and >3% engagement rate
    sponsorship_viable = followers >= 2500 and today["engagement_rate_pct"] >= 3.0
    sponsor_est = round((followers / 1000) * 25, 2) if sponsorship_viable else 0.0

    if score >= 75:
        verdict = "High Income Prospect — Ready for Content Monetization & Brand Deals"
    elif score >= 45:
        verdict = "Moderate Prospect — Build Consistent 10s+ Reels to Trigger Invite"
    else:
        verdict = "Early Growth Stage — Focus on Original Reels & Community Engagement First"

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "current": today,
        "progress": {
            "status": status,
            "days_tracked": days_tracked,
            "follower_delta_7d": follower_delta_7d,
            "follower_delta_30d": follower_delta_30d,
            "viewer_delta_7d": viewer_delta_7d,
        },
        "monetization": {
            "readiness_score": min(score, 100),
            "verdict": verdict,
            "stars_eligible_estimate": stars_ready,
            "subscriptions_eligible_estimate": subscriptions_ready,
            "sponsorship_viable": sponsorship_viable,
            "est_qualified_views_monthly": est_qualified_views,
            "projected_monthly_ad_revenue_usd": {"low": ad_rev_low, "high": ad_rev_high},
            "projected_monthly_sponsorship_usd": sponsor_est,
        },
        "history": history[-90:],  # Keep last 90 days for dashboard charts
    }


def main():
    history = json.loads(HISTORY_FILE.read_text()) if HISTORY_FILE.exists() else []
    today = fetch_page_snapshot()

    # Replace today's entry if re-run on the same UTC day
    history = [h for h in history if h["date"] != today["date"]]
    history.append(today)

    HISTORY_FILE.write_text(json.dumps(history, indent=2))
    report = evaluate_progress_and_monetization(history, today)
    REPORT_FILE.write_text(json.dumps(report, indent=2))
    print(f"Updated analytics for {today['page_name']} | Status: {report['progress']['status']}")


if __name__ == "__main__":
    main()