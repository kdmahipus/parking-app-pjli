from pydantic import BaseModel, validator
from typing import Optional


class VehicleCreate(BaseModel):
    plate_number: str
    make: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None

    @validator('plate_number')
    def validate_plate_number(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Plate number must be at least 2 characters')
        if len(v) > 15:
            raise ValueError('Plate number must not exceed 15 characters')
        return v

    @validator('make', 'model', 'color', pre=True, always=True)
    def validate_optional_fields(cls, v):
        if v is None:
            return v
        v = str(v).strip()
        if len(v) > 50:
            raise ValueError('Field must not exceed 50 characters')
        return v if v else None


class VehicleResponse(BaseModel):
    id: str
    user_id: str
    plate_number: str
    make: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None
    created_at: str
