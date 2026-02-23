from pydantic import BaseModel
from typing import List, Optional
from .enums import SlotStatus


class ParkingSlotCreate(BaseModel):
    label: str
    floor_id: str
    status: SlotStatus = SlotStatus.AVAILABLE


class ParkingSlotResponse(BaseModel):
    id: str
    label: str
    floor_id: str
    building_id: str
    status: SlotStatus
    row: int = 0
    column: int = 0
    ownership_type: Optional[str] = None


class FloorCreate(BaseModel):
    label: str
    building_id: str
    slot_count: int = 10
    slot_labels: Optional[List[str]] = None
    slot_prefix: Optional[str] = None


class FloorResponse(BaseModel):
    id: str
    label: str
    building_id: str
    layout_image_url: Optional[str] = None
    slots: List[ParkingSlotResponse] = []


class BuildingCreate(BaseModel):
    name: str
    address: str
    total_floors: int = 1
    slots_per_floor: int = 10
    slot_prefix: Optional[str] = None


class BuildingResponse(BaseModel):
    id: str
    name: str
    address: str
    total_floors: int
    created_at: str
    floors: List[FloorResponse] = []


class SlotUpdate(BaseModel):
    label: str


class BulkSlotsCreate(BaseModel):
    slot_labels: Optional[List[str]] = None
    slot_count: Optional[int] = None
    slot_prefix: Optional[str] = None
