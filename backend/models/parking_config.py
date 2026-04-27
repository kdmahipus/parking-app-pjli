from pydantic import BaseModel
from typing import Optional


class ParkingConfigCreate(BaseModel):
    building_id: str
    release_time: str = "06:00"
    default_start_time: str = "08:00"
    default_end_time: str = "18:00"
    booking_window_days: int = 7
    no_show_release_enabled: bool = False
    no_show_release_minutes: int = 30
    waitlist_enabled: bool = False
    waitlist_notification_window_minutes: int = 15
    main_building_exclusive: bool = False


class ParkingConfigResponse(BaseModel):
    id: str
    building_id: str
    release_time: str
    default_start_time: str
    default_end_time: str
    booking_window_days: int
    no_show_release_enabled: bool = False
    no_show_release_minutes: int = 30
    waitlist_enabled: bool = False
    waitlist_notification_window_minutes: int = 15
    main_building_exclusive: bool = False


class ParkingConfigPublicResponse(BaseModel):
    """V-02 FIX: trimmed view returned to non-admin users.

    Hides admin-only operational policy fields:
      - no_show_release_enabled / no_show_release_minutes
      - waitlist_enabled / waitlist_notification_window_minutes
      - main_building_exclusive
    """
    id: str
    building_id: str
    release_time: str
    default_start_time: str
    default_end_time: str
    booking_window_days: int
