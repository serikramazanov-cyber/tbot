from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import gspread
from google.oauth2.service_account import Credentials


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


@dataclass(frozen=True)
class WorkObject:
    object_id: str
    object_name: str
    center_lat: float
    center_lon: float
    radius_m: int


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_m = 6371000

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius_m * c


class SheetsService:
    def __init__(
        self,
        spreadsheet_id: str,
        service_account_json: str,
        service_account_info: str,
        timezone: str,
        default_radius_meters: int,
    ) -> None:
        if service_account_info:
            info = json.loads(service_account_info)
            creds = Credentials.from_service_account_info(info, scopes=SCOPES)
        else:
            creds = Credentials.from_service_account_file(
                service_account_json, scopes=SCOPES
            )
        client = gspread.authorize(creds)
        self._spreadsheet = client.open_by_key(spreadsheet_id)
        self._tz = ZoneInfo(timezone)
        self._default_radius_meters = default_radius_meters
        self._ensure_sheets()

    def _ensure_sheets(self) -> None:
        existing = {ws.title for ws in self._spreadsheet.worksheets()}

        if "objects" not in existing:
            ws = self._spreadsheet.add_worksheet(title="objects", rows=200, cols=6)
            ws.append_row(
                ["object_id", "object_name", "center_lat", "center_lon", "radius_m"]
            )

        if "employees" not in existing:
            ws = self._spreadsheet.add_worksheet(title="employees", rows=1000, cols=5)
            ws.append_row(["telegram_user_id", "full_name", "role", "is_active"])

        if "checkins" not in existing:
            ws = self._spreadsheet.add_worksheet(title="checkins", rows=5000, cols=12)
            ws.append_row(
                [
                    "timestamp",
                    "telegram_user_id",
                    "username",
                    "full_name",
                    "object_id",
                    "object_name",
                    "lat",
                    "lon",
                    "distance_m",
                    "status",
                    "comment",
                ]
            )

    def get_objects(self) -> list[WorkObject]:
        ws = self._spreadsheet.worksheet("objects")
        rows = ws.get_all_records()
        result: list[WorkObject] = []
        for row in rows:
            object_id = str(row.get("object_id", "")).strip()
            object_name = str(row.get("object_name", "")).strip()
            if not object_id or not object_name:
                continue

            try:
                center_lat = float(row.get("center_lat"))
                center_lon = float(row.get("center_lon"))
            except (TypeError, ValueError):
                continue

            radius_raw = row.get("radius_m")
            try:
                radius_m = int(radius_raw) if radius_raw not in (None, "") else self._default_radius_meters
            except (TypeError, ValueError):
                radius_m = self._default_radius_meters

            result.append(
                WorkObject(
                    object_id=object_id,
                    object_name=object_name,
                    center_lat=center_lat,
                    center_lon=center_lon,
                    radius_m=max(1, radius_m),
                )
            )
        return result

    def is_employee_active(self, telegram_user_id: int) -> bool:
        ws = self._spreadsheet.worksheet("employees")
        rows = ws.get_all_records()
        for row in rows:
            try:
                user_id = int(row.get("telegram_user_id"))
            except (TypeError, ValueError):
                continue

            if user_id != telegram_user_id:
                continue

            raw = str(row.get("is_active", "")).strip().lower()
            return raw in {"1", "true", "yes", "y", "active"}
        return False

    def append_checkin(
        self,
        telegram_user_id: int,
        username: str,
        full_name: str,
        selected_object: WorkObject,
        user_lat: float,
        user_lon: float,
        comment: str = "",
    ) -> tuple[float, str]:
        distance_m = haversine_distance_m(
            user_lat, user_lon, selected_object.center_lat, selected_object.center_lon
        )
        status = "OK" if distance_m <= selected_object.radius_m else "OUT_OF_RADIUS"
        timestamp = datetime.now(self._tz).strftime("%Y-%m-%d %H:%M:%S")

        ws = self._spreadsheet.worksheet("checkins")
        ws.append_row(
            [
                timestamp,
                telegram_user_id,
                username,
                full_name,
                selected_object.object_id,
                selected_object.object_name,
                user_lat,
                user_lon,
                round(distance_m, 2),
                status,
                comment,
            ]
        )
        return distance_m, status
