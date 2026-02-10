from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    bot_token: str
    spreadsheet_id: str
    google_service_account_json: str
    google_service_account_info: str
    timezone: str
    default_radius_meters: int
    bot_mode: str
    port: int
    webhook_url: str


def get_settings() -> Settings:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    spreadsheet_id = os.getenv("SPREADSHEET_ID", "").strip()
    service_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    service_info = os.getenv("GOOGLE_SERVICE_ACCOUNT_INFO", "").strip()
    timezone = os.getenv("TIMEZONE", "Asia/Almaty").strip()
    radius_raw = os.getenv("DEFAULT_RADIUS_METERS", "150").strip()
    bot_mode = os.getenv("BOT_MODE", "polling").strip().lower()
    port_raw = os.getenv("PORT", "8080").strip()
    webhook_url = os.getenv("WEBHOOK_URL", "").strip()

    if not bot_token:
        raise ValueError("BOT_TOKEN is missing in environment.")
    if not spreadsheet_id:
        raise ValueError("SPREADSHEET_ID is missing in environment.")
    if not service_json and not service_info:
        raise ValueError(
            "Set GOOGLE_SERVICE_ACCOUNT_JSON path or GOOGLE_SERVICE_ACCOUNT_INFO."
        )

    try:
        radius = int(radius_raw)
    except ValueError as exc:
        raise ValueError("DEFAULT_RADIUS_METERS must be an integer.") from exc

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError("PORT must be an integer.") from exc

    if radius <= 0:
        raise ValueError("DEFAULT_RADIUS_METERS must be > 0.")
    if port <= 0:
        raise ValueError("PORT must be > 0.")
    if bot_mode not in {"polling", "webhook"}:
        raise ValueError("BOT_MODE must be 'polling' or 'webhook'.")
    if bot_mode == "webhook" and not webhook_url:
        raise ValueError("WEBHOOK_URL is required when BOT_MODE=webhook.")

    return Settings(
        bot_token=bot_token,
        spreadsheet_id=spreadsheet_id,
        google_service_account_json=service_json,
        google_service_account_info=service_info,
        timezone=timezone,
        default_radius_meters=radius,
        bot_mode=bot_mode,
        port=port,
        webhook_url=webhook_url,
    )
