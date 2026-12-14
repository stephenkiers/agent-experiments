"""The club's policy choices, in one place."""

from datetime import timedelta

REMINDER_BEFORE_TRIP = timedelta(hours=24)
LOGIN_LINK_LIFETIME = timedelta(hours=1)
SESSION_LIFETIME = timedelta(days=365)
LOGIN_URL = "https://club.example/login?token="
