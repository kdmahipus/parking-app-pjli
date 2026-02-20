from pydantic import BaseModel
from typing import Optional


class VehicleCreate(BaseModel):
    plate_number: str
    make: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None


class VehicleResponse(BaseModel):
    id: str
    user_id: str
    plate_number: str
    make: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None
    created_at: str
