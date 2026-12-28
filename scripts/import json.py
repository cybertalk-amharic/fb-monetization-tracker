import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path
from google import genai

REPORT_FILE = Path("docs/latest_report.json")
BRIEFING_FILE = Path("docs/ai_briefing.txt")


def generate_growth_coaching(report: dict) -> str:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    current = report["current"]
    progress = report["progress"]
    monetization = report["monetization"]

    prompt = f"""
You are the Head of Audience Growth & Monetization for "Cyber Talk | የሳይበር ወግ" (a bilingual English & Amharic cybersecurity and scam-alert Facebook Page).

Here is today's live performance snapshot:
- Date: {current['date']}
- Status: {progress['status']}
- Total Followers: {current['followers']} (7d delta: {progress['follower_delta_7d']}, 30d delta: {progress['follower_delta_30d']})
- 28-Day Unique Viewers: {current['unique_viewers_28d']} (7d delta: {progress['viewer_delta_7d']})
- Engagement Rate: {current['engagement_rate_pct']}% (Avg interactions/post: {current['avg_engagement_per_post']})
- Recent Posts Analyzed: {current['recent_posts_analyzed']} (Reactions: {current['reactions']}, Comments: {current['comments']}, Shares: {current['shares']})
- Monetization Readiness Score: {monetization['readiness_score']}/100
- Current Verdict: {monetization['verdict']}

Primary Goals:
1. Raise engagement rate above 3.0%
2. Grow past 2,500 followers and 10,000+ monthly unique viewers to unlock Meta Content Monetization and niche sponsorships.

Produce a concise, actionable daily coaching email with these 4 sections:
1. **Performance Diagnosis (3 bullets):** Plain-English verdict on whether we are progressing or losing momentum today and the #1 bottleneck.
2. **Content Strategy Fix:** One concrete change to make in today's post format, length, or CTA to boost comments and shares.
3. **2 High-Engagement Reel/Post Ideas for Today (English + Natural Broadcast Amharic):** Include a 3-second hook and a closing discussion question for each.
4. **Monetization Milestone Focus:** The single metric to focus on this week.
"""

    interaction = client.interactions.create(
        model="gemini-4-hydrogen",
        input=prompt,
    )
    return interaction.output_text


def send_email(subject: str, body: str) -> None:
    gmail_user = os.environ["GMAIL_USER"]
    gmail_app_password = os.environ["GMAIL_APP_PASSWORD"]
    recipient = os.environ.get("ALERT_EMAIL_TO", gmail_user)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = recipient
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(gmail_user, gmail_app_password)
        smtp.send_message(msg)


def main() -> None:
    report = json.loads(REPORT_FILE.read_text(encoding="utf-8"))
    coaching = generate_growth_coaching(report)
    BRIEFING_FILE.write_text(coaching, encoding="utf-8")

    current = report["current"]
    progress = report["progress"]
    score = report["monetization"]["readiness_score"]

    subject = (
        f"[Cyber Talk FB] {progress['status']} | "
        f"{current['followers']} Followers | Score {score}/100"
    )
    dashboard_url = "https://cybertalk-amharic.github.io/fb-monetization-tracker/"
    full_body = (
        f"Live Dashboard: {dashboard_url}\n"
        f"{'=' * 60}\n\n"
        f"{coaching}\n"
    )

    send_email(subject, full_body)
    print("AI growth briefing generated and emailed successfully.")


if __name__ == "__main__":
    main()