from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import Response
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import jwt
from passlib.context import CryptContext
import pandas as pd
import io
import base64
from enum import Enum
import qrcode
from io import BytesIO

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Config
JWT_SECRET = os.environ.get('JWT_SECRET', 'default-secret-key')
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
JWT_EXPIRATION_HOURS = int(os.environ.get('JWT_EXPIRATION_HOURS', 24))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security
security = HTTPBearer()

# Create the main app
app = FastAPI(title="Cebuana Lhuillier Parking API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ====================== ENUMS ======================
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    ATTENDANT = "attendant"

class ReservationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"

class SlotStatus(str, Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    MAINTENANCE = "maintenance"

# ====================== MODELS ======================
class UserBase(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    company: Optional[str] = None
    role: UserRole = UserRole.USER
    assigned_buildings: List[str] = []

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: str
    last_name: str
    company: Optional[str] = None
    role: UserRole = UserRole.USER
    assigned_buildings: List[str] = []

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    first_name: str
    last_name: str
    company: Optional[str] = None
    role: UserRole
    assigned_buildings: List[str] = []
    is_blocked: bool = False
    created_at: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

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

class ReservationCreate(BaseModel):
    slot_id: str
    vehicle_id: str
    date: str  # YYYY-MM-DD
    start_time: str = "08:00"
    end_time: str = "18:00"
    booking_type: str = "daily"  # daily or weekly
    repeat_weeks: int = 0  # Number of weeks to repeat (0 = no repeat)

class ReservationResponse(BaseModel):
    id: str
    user_id: str
    slot_id: str
    vehicle_id: str
    building_id: str
    floor_id: str
    date: str
    start_time: str
    end_time: str
    status: ReservationStatus
    booking_type: str
    created_at: str
    slot_label: Optional[str] = None
    floor_label: Optional[str] = None
    building_name: Optional[str] = None
    vehicle_plate: Optional[str] = None
    user_name: Optional[str] = None
    photo_url: Optional[str] = None
    qr_code: Optional[str] = None

class ZoneCreate(BaseModel):
    name: str
    building_id: str
    device_id: Optional[str] = None
    assigned_users: List[str] = []

class ZoneResponse(BaseModel):
    id: str
    name: str
    building_id: str
    device_id: Optional[str] = None
    assigned_users: List[str] = []
    created_at: str

class ParkingConfigCreate(BaseModel):
    building_id: str
    release_time: str = "06:00"
    default_start_time: str = "08:00"
    default_end_time: str = "18:00"
    booking_window_days: int = 7

class ParkingConfigResponse(BaseModel):
    id: str
    building_id: str
    release_time: str
    default_start_time: str
    default_end_time: str
    booking_window_days: int

# ====================== AUTH HELPERS ======================
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "password": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("role") != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

async def require_attendant(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("role") not in [UserRole.ATTENDANT, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Attendant access required")
    return current_user

# ====================== QR CODE HELPER ======================
def generate_qr_code(reservation_data: dict) -> str:
    """Generate QR code for a reservation and return as base64 string"""
    qr_content = f"""
CEBUANA LHUILLIER PARKING
Reservation: {reservation_data['id'][:8].upper()}
Date: {reservation_data['date']}
Time: {reservation_data['start_time']} - {reservation_data['end_time']}
Building: {reservation_data.get('building_name', 'N/A')}
Floor: {reservation_data.get('floor_label', 'N/A')}
Slot: {reservation_data.get('slot_label', 'N/A')}
Vehicle: {reservation_data.get('vehicle_plate', 'N/A')}
"""
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_content.strip())
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="#1a2b4a", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return f"data:image/png;base64,{base64.b64encode(buffer.getvalue()).decode()}"

# ====================== AUTH ROUTES ======================
@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": user_data.email,
        "password": hash_password(user_data.password),
        "first_name": user_data.first_name,
        "last_name": user_data.last_name,
        "company": user_data.company,
        "role": user_data.role,
        "assigned_buildings": user_data.assigned_buildings,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_doc)
    
    token = create_access_token({"sub": user_id, "role": user_data.role})
    user_response = UserResponse(
        id=user_id,
        email=user_data.email,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        company=user_data.company,
        role=user_data.role,
        assigned_buildings=user_data.assigned_buildings,
        created_at=user_doc["created_at"]
    )
    
    return TokenResponse(access_token=token, user=user_response)

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_access_token({"sub": user["id"], "role": user["role"]})
    user_response = UserResponse(
        id=user["id"],
        email=user["email"],
        first_name=user["first_name"],
        last_name=user["last_name"],
        company=user.get("company"),
        role=user["role"],
        assigned_buildings=user.get("assigned_buildings", []),
        created_at=user["created_at"]
    )
    
    return TokenResponse(access_token=token, user=user_response)

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)

# ====================== USER MANAGEMENT ======================
@api_router.get("/users", response_model=List[UserResponse])
async def get_users(current_user: dict = Depends(require_admin)):
    users = await db.users.find({}, {"_id": 0, "password": 0}).to_list(1000)
    return [UserResponse(**u) for u in users]

@api_router.post("/users", response_model=UserResponse)
async def create_user(user_data: UserCreate, current_user: dict = Depends(require_admin)):
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": user_data.email,
        "password": hash_password(user_data.password),
        "first_name": user_data.first_name,
        "last_name": user_data.last_name,
        "company": user_data.company,
        "role": user_data.role,
        "assigned_buildings": user_data.assigned_buildings,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_doc)
    return UserResponse(**{k: v for k, v in user_doc.items() if k != "password"})

@api_router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(user_id: str, user_data: UserBase, current_user: dict = Depends(require_admin)):
    result = await db.users.find_one_and_update(
        {"id": user_id},
        {"$set": user_data.model_dump()},
        return_document=True,
        projection={"_id": 0, "password": 0}
    )
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(**result)

@api_router.delete("/users/{user_id}")
async def delete_user(user_id: str, current_user: dict = Depends(require_admin)):
    result = await db.users.delete_one({"id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deleted"}

@api_router.put("/users/{user_id}/block")
async def block_user(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user["role"] == UserRole.ADMIN:
        raise HTTPException(status_code=400, detail="Cannot block an admin user")
    await db.users.update_one({"id": user_id}, {"$set": {"is_blocked": True}})
    return {"message": "User blocked", "user_id": user_id}

@api_router.put("/users/{user_id}/unblock")
async def unblock_user(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one({"id": user_id}, {"$set": {"is_blocked": False}})
    return {"message": "User unblocked", "user_id": user_id}

@api_router.get("/admin/reservations")
async def get_admin_reservations(
    building_id: Optional[str] = None,
    date: Optional[str] = None,
    status: Optional[str] = None,
    user_id: Optional[str] = None,
    current_user: dict = Depends(require_admin)
):
    query = {}
    if building_id:
        query["building_id"] = building_id
    if date:
        query["date"] = date
    if status and status != "all":
        query["status"] = status
    if user_id:
        query["user_id"] = user_id
    
    reservations = await db.reservations.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    
    result = []
    for res in reservations:
        slot = await db.parking_slots.find_one({"id": res["slot_id"]}, {"_id": 0})
        floor = await db.floors.find_one({"id": res.get("floor_id")}, {"_id": 0})
        building = await db.buildings.find_one({"id": res["building_id"]}, {"_id": 0})
        vehicle = await db.vehicles.find_one({"id": res["vehicle_id"]}, {"_id": 0})
        user = await db.users.find_one({"id": res["user_id"]}, {"_id": 0})
        
        result.append(ReservationResponse(
            **{k: v for k, v in res.items() if k not in ('_id',)},
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None
        ))
    
    return result

@api_router.put("/admin/reservations/{reservation_id}/cancel")
async def admin_cancel_reservation(reservation_id: str, current_user: dict = Depends(require_admin)):
    reservation = await db.reservations.find_one({"id": reservation_id}, {"_id": 0})
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation["status"] in [ReservationStatus.CANCELLED, ReservationStatus.COMPLETED]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel a {reservation['status']} reservation")
    
    await db.reservations.update_one(
        {"id": reservation_id},
        {"$set": {"status": ReservationStatus.CANCELLED}}
    )
    return {"message": "Reservation cancelled by admin"}

@api_router.post("/users/bulk-upload")
async def bulk_upload_users(
    file: UploadFile = File(...),
    default_password: str = Form("changeme123"),
    current_user: dict = Depends(require_admin)
):
    try:
        content = await file.read()
        
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(content))
        elif file.filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail="File must be CSV or Excel")
        
        required_columns = ['first_name', 'last_name', 'email']
        for col in required_columns:
            if col not in df.columns:
                raise HTTPException(status_code=400, detail=f"Missing required column: {col}")
        
        created = 0
        skipped = 0
        errors = []
        
        for _, row in df.iterrows():
            try:
                email = str(row['email']).strip()
                existing = await db.users.find_one({"email": email})
                if existing:
                    skipped += 1
                    continue
                
                user_doc = {
                    "id": str(uuid.uuid4()),
                    "email": email,
                    "password": hash_password(default_password),
                    "first_name": str(row['first_name']).strip(),
                    "last_name": str(row['last_name']).strip(),
                    "company": str(row.get('company', '')).strip() if pd.notna(row.get('company')) else None,
                    "role": UserRole.USER,
                    "assigned_buildings": [],
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
                await db.users.insert_one(user_doc)
                created += 1
            except Exception as e:
                errors.append(f"Row {_}: {str(e)}")
        
        return {
            "message": f"Bulk upload complete",
            "created": created,
            "skipped": skipped,
            "errors": errors[:10]
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ====================== VEHICLE MANAGEMENT ======================
@api_router.get("/vehicles", response_model=List[VehicleResponse])
async def get_vehicles(current_user: dict = Depends(get_current_user)):
    query = {} if current_user["role"] == UserRole.ADMIN else {"user_id": current_user["id"]}
    vehicles = await db.vehicles.find(query, {"_id": 0}).to_list(1000)
    return [VehicleResponse(**v) for v in vehicles]

@api_router.post("/vehicles", response_model=VehicleResponse)
async def create_vehicle(vehicle: VehicleCreate, current_user: dict = Depends(get_current_user)):
    vehicle_id = str(uuid.uuid4())
    vehicle_doc = {
        "id": vehicle_id,
        "user_id": current_user["id"],
        "plate_number": vehicle.plate_number.upper(),
        "make": vehicle.make,
        "model": vehicle.model,
        "color": vehicle.color,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.vehicles.insert_one(vehicle_doc)
    return VehicleResponse(**vehicle_doc)

@api_router.delete("/vehicles/{vehicle_id}")
async def delete_vehicle(vehicle_id: str, current_user: dict = Depends(get_current_user)):
    query = {"id": vehicle_id}
    if current_user["role"] != UserRole.ADMIN:
        query["user_id"] = current_user["id"]
    
    result = await db.vehicles.delete_one(query)
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"message": "Vehicle deleted"}

# ====================== BUILDING MANAGEMENT ======================
@api_router.get("/buildings", response_model=List[BuildingResponse])
async def get_buildings(current_user: dict = Depends(get_current_user)):
    buildings = await db.buildings.find({}, {"_id": 0}).to_list(100)
    result = []
    
    for building in buildings:
        floors = await db.floors.find({"building_id": building["id"]}, {"_id": 0}).to_list(100)
        floor_responses = []
        
        for floor in floors:
            slots = await db.parking_slots.find({"floor_id": floor["id"]}, {"_id": 0}).to_list(1000)
            floor_responses.append(FloorResponse(
                id=floor["id"],
                label=floor["label"],
                building_id=floor["building_id"],
                slots=[ParkingSlotResponse(**s) for s in slots]
            ))
        
        result.append(BuildingResponse(
            id=building["id"],
            name=building["name"],
            address=building["address"],
            total_floors=building.get("total_floors", 1),
            created_at=building["created_at"],
            floors=floor_responses
        ))
    
    return result

@api_router.post("/buildings", response_model=BuildingResponse)
async def create_building(building: BuildingCreate, current_user: dict = Depends(require_admin)):
    building_id = str(uuid.uuid4())
    building_doc = {
        "id": building_id,
        "name": building.name,
        "address": building.address,
        "total_floors": building.total_floors,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.buildings.insert_one(building_doc)
    
    # Create floors with slots
    floor_responses = []
    for floor_num in range(1, building.total_floors + 1):
        floor_id = str(uuid.uuid4())
        floor_doc = {
            "id": floor_id,
            "label": f"Floor {floor_num}",
            "building_id": building_id
        }
        await db.floors.insert_one(floor_doc)
        
        # Create slots
        slots = []
        prefix = building.slot_prefix or f"F{floor_num}-"
        for i in range(building.slots_per_floor):
            slot_id = str(uuid.uuid4())
            slot_label = f"{prefix}{i + 1}"
            slot_doc = {
                "id": slot_id,
                "label": slot_label,
                "floor_id": floor_id,
                "building_id": building_id,
                "status": SlotStatus.AVAILABLE,
                "row": i // 5,
                "column": i % 5
            }
            await db.parking_slots.insert_one(slot_doc)
            slots.append(ParkingSlotResponse(**slot_doc))
        
        floor_responses.append(FloorResponse(
            id=floor_id,
            label=f"Floor {floor_num}",
            building_id=building_id,
            slots=slots
        ))
    
    return BuildingResponse(
        id=building_id,
        name=building.name,
        address=building.address,
        total_floors=building.total_floors,
        created_at=building_doc["created_at"],
        floors=floor_responses
    )

@api_router.delete("/buildings/{building_id}")
async def delete_building(building_id: str, current_user: dict = Depends(require_admin)):
    await db.parking_slots.delete_many({"building_id": building_id})
    await db.floors.delete_many({"building_id": building_id})
    result = await db.buildings.delete_one({"id": building_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Building not found")
    return {"message": "Building and all related data deleted"}

@api_router.post("/buildings/{building_id}/floors", response_model=FloorResponse)
async def add_floor(building_id: str, floor: FloorCreate, current_user: dict = Depends(require_admin)):
    building = await db.buildings.find_one({"id": building_id})
    if not building:
        raise HTTPException(status_code=404, detail="Building not found")
    
    floor_id = str(uuid.uuid4())
    floor_doc = {
        "id": floor_id,
        "label": floor.label,
        "building_id": building_id
    }
    await db.floors.insert_one(floor_doc)
    
    # Create slots
    slots = []
    if floor.slot_labels and len(floor.slot_labels) > 0:
        # Use explicit custom labels
        for i, label in enumerate(floor.slot_labels):
            slot_id = str(uuid.uuid4())
            slot_doc = {
                "id": slot_id,
                "label": label,
                "floor_id": floor_id,
                "building_id": building_id,
                "status": SlotStatus.AVAILABLE,
                "row": i // 5,
                "column": i % 5
            }
            await db.parking_slots.insert_one(slot_doc)
            slots.append(ParkingSlotResponse(**slot_doc))
    else:
        # Auto-generate with prefix
        prefix = floor.slot_prefix or f"{floor.label[:2].upper()}-"
        for i in range(floor.slot_count):
            slot_id = str(uuid.uuid4())
            slot_doc = {
                "id": slot_id,
                "label": f"{prefix}{i + 1}",
                "floor_id": floor_id,
                "building_id": building_id,
                "status": SlotStatus.AVAILABLE,
                "row": i // 5,
                "column": i % 5
            }
            await db.parking_slots.insert_one(slot_doc)
            slots.append(ParkingSlotResponse(**slot_doc))
    
    # Update building floor count
    await db.buildings.update_one(
        {"id": building_id},
        {"$inc": {"total_floors": 1}}
    )
    
    return FloorResponse(id=floor_id, label=floor.label, building_id=building_id, slots=slots)

class SlotUpdate(BaseModel):
    label: str

@api_router.put("/slots/{slot_id}")
async def rename_slot(slot_id: str, update: SlotUpdate, current_user: dict = Depends(require_admin)):
    slot = await db.parking_slots.find_one({"id": slot_id}, {"_id": 0})
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    await db.parking_slots.update_one({"id": slot_id}, {"$set": {"label": update.label}})
    return {"message": "Slot renamed", "slot_id": slot_id, "new_label": update.label}

class BulkSlotsCreate(BaseModel):
    slot_labels: Optional[List[str]] = None
    slot_count: Optional[int] = None
    slot_prefix: Optional[str] = None

@api_router.post("/floors/{floor_id}/slots")
async def add_slots_to_floor(floor_id: str, data: BulkSlotsCreate, current_user: dict = Depends(require_admin)):
    floor = await db.floors.find_one({"id": floor_id}, {"_id": 0})
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")
    
    building_id = floor["building_id"]
    existing_slots = await db.parking_slots.find({"floor_id": floor_id}, {"_id": 0}).to_list(1000)
    existing_count = len(existing_slots)
    
    new_slots = []
    if data.slot_labels and len(data.slot_labels) > 0:
        for i, label in enumerate(data.slot_labels):
            slot_id = str(uuid.uuid4())
            idx = existing_count + i
            slot_doc = {
                "id": slot_id,
                "label": label,
                "floor_id": floor_id,
                "building_id": building_id,
                "status": SlotStatus.AVAILABLE,
                "row": idx // 5,
                "column": idx % 5
            }
            await db.parking_slots.insert_one(slot_doc)
            new_slots.append(ParkingSlotResponse(**slot_doc))
    elif data.slot_count and data.slot_count > 0:
        prefix = data.slot_prefix or f"{floor['label'][:2].upper()}-"
        start_num = existing_count + 1
        for i in range(data.slot_count):
            slot_id = str(uuid.uuid4())
            idx = existing_count + i
            slot_doc = {
                "id": slot_id,
                "label": f"{prefix}{start_num + i}",
                "floor_id": floor_id,
                "building_id": building_id,
                "status": SlotStatus.AVAILABLE,
                "row": idx // 5,
                "column": idx % 5
            }
            await db.parking_slots.insert_one(slot_doc)
            new_slots.append(ParkingSlotResponse(**slot_doc))
    else:
        raise HTTPException(status_code=400, detail="Provide either slot_labels or slot_count")
    
    return {"message": f"Added {len(new_slots)} slots", "slots": new_slots}

@api_router.delete("/slots/{slot_id}")
async def delete_slot(slot_id: str, current_user: dict = Depends(require_admin)):
    slot = await db.parking_slots.find_one({"id": slot_id}, {"_id": 0})
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    active = await db.reservations.find_one({
        "slot_id": slot_id,
        "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
    })
    if active:
        raise HTTPException(status_code=400, detail="Cannot delete slot with active reservations")
    await db.parking_slots.delete_one({"id": slot_id})
    return {"message": "Slot deleted"}

# ====================== RESERVATION MANAGEMENT ======================
@api_router.get("/reservations", response_model=List[ReservationResponse])
async def get_reservations(
    building_id: Optional[str] = None,
    date: Optional[str] = None,
    status: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    query = {}
    
    if current_user["role"] == UserRole.USER:
        query["user_id"] = current_user["id"]
    elif current_user["role"] == UserRole.ATTENDANT:
        if current_user.get("assigned_buildings"):
            query["building_id"] = {"$in": current_user["assigned_buildings"]}
    
    if building_id:
        query["building_id"] = building_id
    if date:
        query["date"] = date
    if status:
        query["status"] = status
    
    reservations = await db.reservations.find(query, {"_id": 0}).to_list(1000)
    
    # Enrich with related data
    result = []
    for res in reservations:
        slot = await db.parking_slots.find_one({"id": res["slot_id"]}, {"_id": 0})
        floor = await db.floors.find_one({"id": res["floor_id"]}, {"_id": 0}) if res.get("floor_id") else None
        building = await db.buildings.find_one({"id": res["building_id"]}, {"_id": 0})
        vehicle = await db.vehicles.find_one({"id": res["vehicle_id"]}, {"_id": 0})
        user = await db.users.find_one({"id": res["user_id"]}, {"_id": 0, "password": 0})
        
        result.append(ReservationResponse(
            **{k: v for k, v in res.items() if k not in ('_id',)},
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None
        ))
    
    return result

class CreateReservationResult(BaseModel):
    message: str
    reservations: List[ReservationResponse]
    count: int

@api_router.post("/reservations")
async def create_reservation(reservation: ReservationCreate, current_user: dict = Depends(get_current_user)):
    # Check if user is blocked
    if current_user.get("is_blocked"):
        raise HTTPException(status_code=403, detail="Your account has been blocked from making reservations. Please contact your administrator.")
    
    # Get slot info
    slot = await db.parking_slots.find_one({"id": reservation.slot_id}, {"_id": 0})
    if not slot:
        raise HTTPException(status_code=404, detail="Parking slot not found")
    
    # Check zone restrictions - if zones exist for this building, user must be assigned
    if current_user["role"] != UserRole.ADMIN:
        building_zones = await db.zones.find({"building_id": slot["building_id"]}, {"_id": 0}).to_list(100)
        if building_zones:
            user_in_zone = any(current_user["id"] in z.get("assigned_users", []) for z in building_zones)
            if not user_in_zone:
                raise HTTPException(
                    status_code=403,
                    detail="You are not assigned to this building. Please contact your administrator to get zone access."
                )
    
    # Check if slot is available for the date and time
    existing_slot = await db.reservations.find_one({
        "slot_id": reservation.slot_id,
        "date": reservation.date,
        "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
    })
    if existing_slot:
        raise HTTPException(status_code=400, detail="Slot already reserved for this date")
    
    # Verify vehicle belongs to user
    vehicle = await db.vehicles.find_one({"id": reservation.vehicle_id}, {"_id": 0})
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if vehicle["user_id"] != current_user["id"] and current_user["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Vehicle does not belong to you")
    
    # Get building and floor info
    floor = await db.floors.find_one({"id": slot["floor_id"]}, {"_id": 0})
    building = await db.buildings.find_one({"id": slot["building_id"]}, {"_id": 0})
    
    def time_to_minutes(t):
        h, m = map(int, t.split(':'))
        return h * 60 + m
    
    new_start = time_to_minutes(reservation.start_time)
    new_end = time_to_minutes(reservation.end_time)
    
    # Calculate dates for repeat booking
    base_date = datetime.strptime(reservation.date, "%Y-%m-%d")
    dates_to_book = [reservation.date]
    
    if reservation.repeat_weeks > 0:
        for week in range(1, reservation.repeat_weeks + 1):
            future_date = base_date + timedelta(weeks=week)
            dates_to_book.append(future_date.strftime("%Y-%m-%d"))
    
    created_reservations = []
    
    for booking_date in dates_to_book:
        existing_slot_check = await db.reservations.find_one({
            "slot_id": reservation.slot_id,
            "date": booking_date,
            "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
        })
        if existing_slot_check:
            if len(dates_to_book) > 1:
                continue
            else:
                raise HTTPException(status_code=400, detail="Slot already reserved for this date")
        
        user_bookings = await db.reservations.find({
            "user_id": current_user["id"],
            "date": booking_date,
            "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
        }, {"_id": 0}).to_list(100)
        
        has_overlap = False
        for booking in user_bookings:
            existing_start = time_to_minutes(booking["start_time"])
            existing_end = time_to_minutes(booking["end_time"])
            if new_start < existing_end and new_end > existing_start:
                has_overlap = True
                break
        
        if has_overlap:
            if len(dates_to_book) > 1:
                continue
            else:
                raise HTTPException(
                    status_code=400, 
                    detail=f"You already have a booking that overlaps with this time on {booking_date}."
                )
        
        reservation_id = str(uuid.uuid4())
        
        # Generate QR code
        qr_data = {
            "id": reservation_id,
            "date": booking_date,
            "start_time": reservation.start_time,
            "end_time": reservation.end_time,
            "slot_label": slot["label"],
            "floor_label": floor["label"] if floor else None,
            "building_name": building["name"] if building else None,
            "vehicle_plate": vehicle["plate_number"]
        }
        qr_code_base64 = generate_qr_code(qr_data)
        
        res_doc = {
            "id": reservation_id,
            "user_id": current_user["id"],
            "slot_id": reservation.slot_id,
            "vehicle_id": reservation.vehicle_id,
            "building_id": slot["building_id"],
            "floor_id": slot["floor_id"],
            "date": booking_date,
            "start_time": reservation.start_time,
            "end_time": reservation.end_time,
            "status": ReservationStatus.PENDING,
            "booking_type": reservation.booking_type,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "photo_url": None,
            "qr_code": qr_code_base64
        }
        
        await db.reservations.insert_one(res_doc)
        
        created_reservations.append(ReservationResponse(
            **{k: v for k, v in res_doc.items() if k != '_id'},
            slot_label=slot["label"],
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"],
            user_name=f"{current_user['first_name']} {current_user['last_name']}"
        ))
    
    if not created_reservations:
        raise HTTPException(status_code=400, detail="Could not create any reservations. All dates may be unavailable.")
    
    if len(created_reservations) == 1:
        return created_reservations[0]
    
    return CreateReservationResult(
        message=f"Created {len(created_reservations)} reservations",
        reservations=created_reservations,
        count=len(created_reservations)
    )

@api_router.get("/reservations/{reservation_id}/qr")
async def get_reservation_qr(reservation_id: str, current_user: dict = Depends(get_current_user)):
    query = {"id": reservation_id}
    if current_user["role"] == UserRole.USER:
        query["user_id"] = current_user["id"]
    
    reservation = await db.reservations.find_one(query, {"_id": 0})
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    
    qr_code = reservation.get("qr_code")
    if not qr_code:
        # Generate QR code if not stored
        slot = await db.parking_slots.find_one({"id": reservation["slot_id"]}, {"_id": 0})
        floor = await db.floors.find_one({"id": reservation.get("floor_id")}, {"_id": 0})
        building = await db.buildings.find_one({"id": reservation["building_id"]}, {"_id": 0})
        vehicle = await db.vehicles.find_one({"id": reservation["vehicle_id"]}, {"_id": 0})
        
        qr_data = {
            "id": reservation["id"],
            "date": reservation["date"],
            "start_time": reservation["start_time"],
            "end_time": reservation["end_time"],
            "slot_label": slot["label"] if slot else "N/A",
            "floor_label": floor["label"] if floor else "N/A",
            "building_name": building["name"] if building else "N/A",
            "vehicle_plate": vehicle["plate_number"] if vehicle else "N/A"
        }
        qr_code = generate_qr_code(qr_data)
        
        # Store for future use
        await db.reservations.update_one(
            {"id": reservation_id},
            {"$set": {"qr_code": qr_code}}
        )
    
    return {"qr_code": qr_code, "reservation_id": reservation_id}

@api_router.put("/reservations/{reservation_id}/cancel")
async def cancel_reservation(reservation_id: str, current_user: dict = Depends(get_current_user)):
    query = {"id": reservation_id}
    if current_user["role"] == UserRole.USER:
        query["user_id"] = current_user["id"]
    
    result = await db.reservations.find_one_and_update(
        query,
        {"$set": {"status": ReservationStatus.CANCELLED}},
        return_document=True,
        projection={"_id": 0}
    )
    if not result:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return {"message": "Reservation cancelled", "reservation": result}

@api_router.put("/reservations/{reservation_id}/confirm")
async def confirm_reservation(
    reservation_id: str,
    photo: Optional[str] = None,
    current_user: dict = Depends(require_attendant)
):
    update_data = {"status": ReservationStatus.CONFIRMED}
    if photo:
        update_data["photo_url"] = photo
    
    result = await db.reservations.find_one_and_update(
        {"id": reservation_id},
        {"$set": update_data},
        return_document=True,
        projection={"_id": 0}
    )
    if not result:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return {"message": "Reservation confirmed", "reservation": result}

class ConfirmReservationRequest(BaseModel):
    photo: Optional[str] = None

@api_router.post("/reservations/{reservation_id}/confirm-with-photo")
async def confirm_reservation_with_photo(
    reservation_id: str,
    request: ConfirmReservationRequest,
    current_user: dict = Depends(require_attendant)
):
    update_data = {"status": ReservationStatus.CONFIRMED}
    if request.photo:
        update_data["photo_url"] = request.photo
    
    result = await db.reservations.find_one_and_update(
        {"id": reservation_id},
        {"$set": update_data},
        return_document=True,
        projection={"_id": 0}
    )
    if not result:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return {"message": "Reservation confirmed", "reservation": result}

# ====================== ZONE MANAGEMENT ======================
@api_router.get("/zones", response_model=List[ZoneResponse])
async def get_zones(current_user: dict = Depends(require_admin)):
    zones = await db.zones.find({}, {"_id": 0}).to_list(100)
    return [ZoneResponse(**z) for z in zones]

@api_router.post("/zones", response_model=ZoneResponse)
async def create_zone(zone: ZoneCreate, current_user: dict = Depends(require_admin)):
    zone_id = str(uuid.uuid4())
    zone_doc = {
        "id": zone_id,
        "name": zone.name,
        "building_id": zone.building_id,
        "device_id": zone.device_id,
        "assigned_users": zone.assigned_users,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.zones.insert_one(zone_doc)
    # Sync assigned_buildings for each user
    for uid in zone.assigned_users:
        await db.users.update_one(
            {"id": uid},
            {"$addToSet": {"assigned_buildings": zone.building_id}}
        )
    return ZoneResponse(**zone_doc)

class ZoneUpdate(BaseModel):
    name: Optional[str] = None
    building_id: Optional[str] = None
    device_id: Optional[str] = None
    assigned_users: Optional[List[str]] = None

@api_router.put("/zones/{zone_id}", response_model=ZoneResponse)
async def update_zone(zone_id: str, update: ZoneUpdate, current_user: dict = Depends(require_admin)):
    zone = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    update_data = {k: v for k, v in update.dict().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    # If users changed, sync assigned_buildings
    if "assigned_users" in update_data:
        old_users = set(zone.get("assigned_users", []))
        new_users = set(update_data["assigned_users"])
        building_id = update_data.get("building_id", zone["building_id"])
        
        # Remove building from users who were removed
        removed = old_users - new_users
        for uid in removed:
            # Check if user is still in another zone for same building
            other_zone = await db.zones.find_one({
                "id": {"$ne": zone_id},
                "building_id": building_id,
                "assigned_users": uid
            })
            if not other_zone:
                await db.users.update_one(
                    {"id": uid},
                    {"$pull": {"assigned_buildings": building_id}}
                )
        
        # Add building to newly assigned users
        added = new_users - old_users
        for uid in added:
            await db.users.update_one(
                {"id": uid},
                {"$addToSet": {"assigned_buildings": building_id}}
            )
    
    await db.zones.update_one({"id": zone_id}, {"$set": update_data})
    updated = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    return ZoneResponse(**updated)

@api_router.delete("/zones/{zone_id}")
async def delete_zone(zone_id: str, current_user: dict = Depends(require_admin)):
    zone = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    # Remove building assignment from users who were in this zone
    building_id = zone["building_id"]
    for uid in zone.get("assigned_users", []):
        other_zone = await db.zones.find_one({
            "id": {"$ne": zone_id},
            "building_id": building_id,
            "assigned_users": uid
        })
        if not other_zone:
            await db.users.update_one(
                {"id": uid},
                {"$pull": {"assigned_buildings": building_id}}
            )
    
    await db.zones.delete_one({"id": zone_id})
    return {"message": "Zone deleted"}

@api_router.get("/zones/user-buildings")
async def get_user_building_assignments(current_user: dict = Depends(get_current_user)):
    """Get buildings the current user is assigned to via zones."""
    zones = await db.zones.find(
        {"assigned_users": current_user["id"]},
        {"_id": 0}
    ).to_list(100)
    building_ids = list(set(z["building_id"] for z in zones))
    return {"building_ids": building_ids, "zones": [ZoneResponse(**z) for z in zones]}

# ====================== PARKING CONFIG ======================
@api_router.get("/parking-config/{building_id}", response_model=ParkingConfigResponse)
async def get_parking_config(building_id: str, current_user: dict = Depends(get_current_user)):
    config = await db.parking_configs.find_one({"building_id": building_id}, {"_id": 0})
    if not config:
        # Return default config
        return ParkingConfigResponse(
            id="default",
            building_id=building_id,
            release_time="06:00",
            default_start_time="08:00",
            default_end_time="18:00",
            booking_window_days=7
        )
    return ParkingConfigResponse(**config)

@api_router.post("/parking-config", response_model=ParkingConfigResponse)
async def save_parking_config(config: ParkingConfigCreate, current_user: dict = Depends(require_admin)):
    existing = await db.parking_configs.find_one({"building_id": config.building_id})
    
    config_doc = {
        "id": existing["id"] if existing else str(uuid.uuid4()),
        "building_id": config.building_id,
        "release_time": config.release_time,
        "default_start_time": config.default_start_time,
        "default_end_time": config.default_end_time,
        "booking_window_days": config.booking_window_days
    }
    
    if existing:
        await db.parking_configs.update_one(
            {"building_id": config.building_id},
            {"$set": config_doc}
        )
    else:
        await db.parking_configs.insert_one(config_doc)
    
    return ParkingConfigResponse(**config_doc)

# ====================== REPORTS & ANALYTICS ======================
@api_router.get("/reports/stats")
async def get_stats(
    building_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(require_admin)
):
    query = {}
    if building_id:
        query["building_id"] = building_id
    if start_date and end_date:
        query["date"] = {"$gte": start_date, "$lte": end_date}
    
    # Get reservations
    reservations = await db.reservations.find(query, {"_id": 0}).to_list(10000)
    
    # Calculate stats
    total_reservations = len(reservations)
    confirmed = len([r for r in reservations if r["status"] == ReservationStatus.CONFIRMED])
    cancelled = len([r for r in reservations if r["status"] == ReservationStatus.CANCELLED])
    pending = len([r for r in reservations if r["status"] == ReservationStatus.PENDING])
    
    # Get building count
    buildings_count = await db.buildings.count_documents({})
    
    # Get total slots
    total_slots = await db.parking_slots.count_documents({})
    
    # Get total users
    total_users = await db.users.count_documents({"role": UserRole.USER})
    
    # Daily breakdown
    daily_stats = {}
    for res in reservations:
        date = res["date"]
        if date not in daily_stats:
            daily_stats[date] = {"date": date, "total": 0, "confirmed": 0, "cancelled": 0}
        daily_stats[date]["total"] += 1
        if res["status"] == ReservationStatus.CONFIRMED:
            daily_stats[date]["confirmed"] += 1
        elif res["status"] == ReservationStatus.CANCELLED:
            daily_stats[date]["cancelled"] += 1
    
    # Building breakdown
    building_stats = {}
    for res in reservations:
        bid = res["building_id"]
        if bid not in building_stats:
            building = await db.buildings.find_one({"id": bid}, {"_id": 0})
            building_stats[bid] = {
                "building_id": bid,
                "building_name": building["name"] if building else "Unknown",
                "total": 0,
                "confirmed": 0
            }
        building_stats[bid]["total"] += 1
        if res["status"] == ReservationStatus.CONFIRMED:
            building_stats[bid]["confirmed"] += 1
    
    return {
        "summary": {
            "total_reservations": total_reservations,
            "confirmed": confirmed,
            "cancelled": cancelled,
            "pending": pending,
            "buildings_count": buildings_count,
            "total_slots": total_slots,
            "total_users": total_users,
            "occupancy_rate": round((confirmed / total_slots * 100) if total_slots > 0 else 0, 2)
        },
        "daily_breakdown": list(daily_stats.values()),
        "building_breakdown": list(building_stats.values())
    }

@api_router.get("/reports/ai-insights")
async def get_ai_insights(
    building_id: Optional[str] = None,
    current_user: dict = Depends(require_admin)
):
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        # Get stats for AI analysis
        query = {}
        if building_id:
            query["building_id"] = building_id
        
        reservations = await db.reservations.find(query, {"_id": 0}).to_list(1000)
        buildings = await db.buildings.find({}, {"_id": 0}).to_list(100)
        total_slots = await db.parking_slots.count_documents({})
        total_users = await db.users.count_documents({"role": UserRole.USER})
        
        # Prepare data summary
        confirmed_count = len([r for r in reservations if r["status"] == ReservationStatus.CONFIRMED])
        cancelled_count = len([r for r in reservations if r["status"] == ReservationStatus.CANCELLED])
        
        # Get peak hours
        hours_distribution = {}
        for res in reservations:
            start = res.get("start_time", "08:00")
            if start not in hours_distribution:
                hours_distribution[start] = 0
            hours_distribution[start] += 1
        
        data_summary = f"""
        Parking System Data:
        - Total Buildings: {len(buildings)}
        - Total Parking Slots: {total_slots}
        - Total Users: {total_users}
        - Total Reservations: {len(reservations)}
        - Confirmed: {confirmed_count}
        - Cancelled: {cancelled_count}
        - Occupancy Rate: {round((confirmed_count / total_slots * 100) if total_slots > 0 else 0, 2)}%
        - Peak Hours Distribution: {hours_distribution}
        """
        
        api_key = os.environ.get('EMERGENT_LLM_KEY')
        if not api_key:
            return {"insights": "AI insights not available. Please configure EMERGENT_LLM_KEY."}
        
        chat = LlmChat(
            api_key=api_key,
            session_id=f"parking-insights-{current_user['id']}",
            system_message="You are a parking analytics expert. Analyze the data and provide 3-5 actionable insights about parking usage patterns, recommendations for optimization, and predictions. Be concise and business-focused."
        ).with_model("openai", "gpt-4o")
        
        user_message = UserMessage(text=f"Analyze this parking data and provide insights:\n{data_summary}")
        response = await chat.send_message(user_message)
        
        return {"insights": response}
    except Exception as e:
        logger.error(f"AI insights error: {e}")
        return {"insights": f"Unable to generate AI insights: {str(e)}"}

# ====================== SLOT AVAILABILITY ======================
@api_router.get("/slots/available")
async def get_available_slots(
    building_id: str,
    date: str,
    floor_id: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    query = {"building_id": building_id}
    if floor_id:
        query["floor_id"] = floor_id
    
    slots = await db.parking_slots.find(query, {"_id": 0}).to_list(1000)
    
    # Get reservations for the date
    reserved_slot_ids = set()
    reservations = await db.reservations.find({
        "building_id": building_id,
        "date": date,
        "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
    }, {"_id": 0}).to_list(1000)
    
    for res in reservations:
        reserved_slot_ids.add(res["slot_id"])
    
    # Mark availability
    result = []
    for slot in slots:
        slot_data = ParkingSlotResponse(**slot)
        is_available = slot["id"] not in reserved_slot_ids and slot["status"] == SlotStatus.AVAILABLE
        result.append({
            **slot_data.model_dump(),
            "is_available": is_available
        })
    
    return result

# ====================== ATTENDANT ROUTES ======================
@api_router.get("/attendant/daily-reservations")
async def get_attendant_daily_reservations(
    date: Optional[str] = None,
    current_user: dict = Depends(require_attendant)
):
    if not date:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    query = {"date": date}
    if current_user["role"] == UserRole.ATTENDANT and current_user.get("assigned_buildings"):
        query["building_id"] = {"$in": current_user["assigned_buildings"]}
    
    reservations = await db.reservations.find(query, {"_id": 0}).to_list(1000)
    
    result = []
    for res in reservations:
        slot = await db.parking_slots.find_one({"id": res["slot_id"]}, {"_id": 0})
        building = await db.buildings.find_one({"id": res["building_id"]}, {"_id": 0})
        vehicle = await db.vehicles.find_one({"id": res["vehicle_id"]}, {"_id": 0})
        user = await db.users.find_one({"id": res["user_id"]}, {"_id": 0, "password": 0})
        floor = await db.floors.find_one({"id": res.get("floor_id")}, {"_id": 0}) if res.get("floor_id") else None
        
        result.append(ReservationResponse(
            **{k: v for k, v in res.items() if k not in ('_id',)},
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None
        ))
    
    return result

# ====================== ROOT ======================
@api_router.get("/")
async def root():
    return {"message": "Cebuana Lhuillier Parking API", "version": "1.0.0"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
