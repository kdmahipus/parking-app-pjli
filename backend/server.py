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
import asyncio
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

# Static files directory for uploads
UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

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
    NO_SHOW = "no_show"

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
    main_building: Optional[str] = None
    tags: List[str] = []

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: str
    last_name: str
    company: Optional[str] = None
    role: UserRole = UserRole.USER
    assigned_buildings: List[str] = []
    main_building: Optional[str] = None
    tags: List[str] = []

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
    main_building: Optional[str] = None
    tags: List[str] = []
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

class ReservationCreate(BaseModel):
    slot_id: str
    vehicle_id: str
    dates: List[str]  # List of YYYY-MM-DD strings (up to 7)
    start_time: str = "08:00"
    end_time: str = "18:00"
    reason: Optional[str] = None  # Required when booking outside main building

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
    booking_type: str = "daily"
    created_at: str
    slot_label: Optional[str] = None
    floor_label: Optional[str] = None
    building_name: Optional[str] = None
    vehicle_plate: Optional[str] = None
    user_name: Optional[str] = None
    photo_url: Optional[str] = None
    qr_code: Optional[str] = None
    no_show_reported: bool = False
    reason: Optional[str] = None

class ZoneCreate(BaseModel):
    name: str
    building_ids: List[str] = []
    user_ids: List[str] = []

class ZoneResponse(BaseModel):
    id: str
    name: str
    building_ids: List[str] = []
    user_ids: List[str] = []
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
    qr_content = f"""CEBUANA LHUILLIER PARKING
Reservation: {reservation_data['id'][:8].upper()}
Date: {reservation_data['date']}
Time: {reservation_data['start_time']} - {reservation_data['end_time']}
Building: {reservation_data.get('building_name', 'N/A')}
Floor: {reservation_data.get('floor_label', 'N/A')}
Slot: {reservation_data.get('slot_label', 'N/A')}
Vehicle: {reservation_data.get('vehicle_plate', 'N/A')}"""
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_content.strip())
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="#1a2b4a", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return f"data:image/png;base64,{base64.b64encode(buffer.getvalue()).decode()}"

# ====================== BATCH FETCH HELPER ======================
async def batch_enrich_reservations(reservations: list) -> list:
    """Batch-fetch related entities for a list of reservations to avoid N+1 queries."""
    if not reservations:
        return []

    slot_ids = list({r["slot_id"] for r in reservations})
    floor_ids = list({r.get("floor_id") for r in reservations if r.get("floor_id")})
    building_ids = list({r["building_id"] for r in reservations})
    vehicle_ids = list({r["vehicle_id"] for r in reservations})
    user_ids = list({r["user_id"] for r in reservations})

    slots_list, floors_list, buildings_list, vehicles_list, users_list = await asyncio.gather(
        db.parking_slots.find({"id": {"$in": slot_ids}}, {"_id": 0}).to_list(len(slot_ids)),
        db.floors.find({"id": {"$in": floor_ids}}, {"_id": 0}).to_list(len(floor_ids)) if floor_ids else asyncio.coroutine(lambda: [])(),
        db.buildings.find({"id": {"$in": building_ids}}, {"_id": 0}).to_list(len(building_ids)),
        db.vehicles.find({"id": {"$in": vehicle_ids}}, {"_id": 0}).to_list(len(vehicle_ids)),
        db.users.find({"id": {"$in": user_ids}}, {"_id": 0, "password": 0}).to_list(len(user_ids)),
    )

    slot_map = {s["id"]: s for s in slots_list}
    floor_map = {f["id"]: f for f in floors_list}
    building_map = {b["id"]: b for b in buildings_list}
    vehicle_map = {v["id"]: v for v in vehicles_list}
    user_map = {u["id"]: u for u in users_list}

    result = []
    for res in reservations:
        slot = slot_map.get(res["slot_id"])
        floor = floor_map.get(res.get("floor_id"))
        building = building_map.get(res["building_id"])
        vehicle = vehicle_map.get(res["vehicle_id"])
        user = user_map.get(res["user_id"])

        result.append(ReservationResponse(
            id=res["id"],
            user_id=res["user_id"],
            slot_id=res["slot_id"],
            vehicle_id=res["vehicle_id"],
            building_id=res["building_id"],
            floor_id=res.get("floor_id", ""),
            date=res["date"],
            start_time=res["start_time"],
            end_time=res["end_time"],
            status=res["status"],
            booking_type=res.get("booking_type", "daily"),
            created_at=res["created_at"],
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None,
            photo_url=res.get("photo_url"),
            qr_code=res.get("qr_code"),
            no_show_reported=res.get("no_show_reported", False),
            reason=res.get("reason")
        ))
    return result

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
        "main_building": user_data.main_building,
        "tags": user_data.tags,
        "is_blocked": False,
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
        main_building=user_data.main_building,
        tags=user_data.tags,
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
        main_building=user.get("main_building"),
        tags=user.get("tags", []),
        is_blocked=user.get("is_blocked", False),
        created_at=user["created_at"]
    )
    
    return TokenResponse(access_token=token, user=user_response)

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        first_name=current_user["first_name"],
        last_name=current_user["last_name"],
        company=current_user.get("company"),
        role=current_user["role"],
        assigned_buildings=current_user.get("assigned_buildings", []),
        main_building=current_user.get("main_building"),
        tags=current_user.get("tags", []),
        is_blocked=current_user.get("is_blocked", False),
        created_at=current_user["created_at"]
    )

# ====================== USER MANAGEMENT ======================
@api_router.get("/users", response_model=List[UserResponse])
async def get_users(current_user: dict = Depends(require_admin)):
    users = await db.users.find({}, {"_id": 0, "password": 0}).to_list(1000)
    return [UserResponse(
        id=u["id"],
        email=u["email"],
        first_name=u["first_name"],
        last_name=u["last_name"],
        company=u.get("company"),
        role=u["role"],
        assigned_buildings=u.get("assigned_buildings", []),
        main_building=u.get("main_building"),
        tags=u.get("tags", []),
        is_blocked=u.get("is_blocked", False),
        created_at=u["created_at"]
    ) for u in users]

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
        "main_building": user_data.main_building,
        "tags": user_data.tags,
        "is_blocked": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_doc)
    return UserResponse(
        id=user_id,
        email=user_data.email,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        company=user_data.company,
        role=user_data.role,
        assigned_buildings=user_data.assigned_buildings,
        main_building=user_data.main_building,
        tags=user_data.tags,
        created_at=user_doc["created_at"]
    )

@api_router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(user_id: str, user_data: UserBase, current_user: dict = Depends(require_admin)):
    update_data = {
        "email": user_data.email,
        "first_name": user_data.first_name,
        "last_name": user_data.last_name,
        "company": user_data.company,
        "role": user_data.role,
        "assigned_buildings": user_data.assigned_buildings,
        "main_building": user_data.main_building,
        "tags": user_data.tags,
    }
    result = await db.users.find_one_and_update(
        {"id": user_id},
        {"$set": update_data},
        return_document=True,
        projection={"_id": 0, "password": 0}
    )
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=result["id"],
        email=result["email"],
        first_name=result["first_name"],
        last_name=result["last_name"],
        company=result.get("company"),
        role=result["role"],
        assigned_buildings=result.get("assigned_buildings", []),
        main_building=result.get("main_building"),
        tags=result.get("tags", []),
        is_blocked=result.get("is_blocked", False),
        created_at=result["created_at"]
    )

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

class AssignMainBuildingRequest(BaseModel):
    main_building: Optional[str] = None

@api_router.put("/users/{user_id}/main-building")
async def assign_main_building(user_id: str, data: AssignMainBuildingRequest, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if data.main_building:
        building = await db.buildings.find_one({"id": data.main_building}, {"_id": 0})
        if not building:
            raise HTTPException(status_code=404, detail="Building not found")
    await db.users.update_one({"id": user_id}, {"$set": {"main_building": data.main_building}})
    return {"message": "Main building assigned", "user_id": user_id, "main_building": data.main_building}

class UpdateTagsRequest(BaseModel):
    tags: List[str] = []

@api_router.put("/users/{user_id}/tags")
async def update_user_tags(user_id: str, data: UpdateTagsRequest, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one({"id": user_id}, {"$set": {"tags": data.tags}})
    return {"message": "Tags updated", "user_id": user_id, "tags": data.tags}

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
            id=res["id"],
            user_id=res["user_id"],
            slot_id=res["slot_id"],
            vehicle_id=res["vehicle_id"],
            building_id=res["building_id"],
            floor_id=res.get("floor_id", ""),
            date=res["date"],
            start_time=res["start_time"],
            end_time=res["end_time"],
            status=res["status"],
            booking_type=res.get("booking_type", "daily"),
            created_at=res["created_at"],
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None,
            photo_url=res.get("photo_url"),
            qr_code=res.get("qr_code"),
            no_show_reported=res.get("no_show_reported", False),
            reason=res.get("reason")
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
        
        for idx, row in df.iterrows():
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
                    "main_building": None,
                    "tags": [],
                    "is_blocked": False,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
                await db.users.insert_one(user_doc)
                created += 1
            except Exception as e:
                errors.append(f"Row {idx}: {str(e)}")
        
        return {
            "message": "Bulk upload complete",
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
                layout_image_url=floor.get("layout_image_url"),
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
    
    floor_responses = []
    for floor_num in range(1, building.total_floors + 1):
        floor_id = str(uuid.uuid4())
        floor_doc = {
            "id": floor_id,
            "label": f"Floor {floor_num}",
            "building_id": building_id,
            "layout_image_url": None
        }
        await db.floors.insert_one(floor_doc)
        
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
        "building_id": building_id,
        "layout_image_url": None
    }
    await db.floors.insert_one(floor_doc)
    
    slots = []
    if floor.slot_labels and len(floor.slot_labels) > 0:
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
    
    await db.buildings.update_one({"id": building_id}, {"$inc": {"total_floors": 1}})
    
    return FloorResponse(id=floor_id, label=floor.label, building_id=building_id, slots=slots)

# ====================== FLOOR LAYOUT IMAGE ======================
@api_router.post("/floors/{floor_id}/layout")
async def upload_floor_layout(floor_id: str, file: UploadFile = File(...), current_user: dict = Depends(require_admin)):
    floor = await db.floors.find_one({"id": floor_id}, {"_id": 0})
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")
    
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 10MB)")
    
    ext = file.filename.split('.')[-1] if '.' in file.filename else 'png'
    filename = f"floor_{floor_id}.{ext}"
    filepath = UPLOAD_DIR / filename
    
    with open(filepath, "wb") as f:
        f.write(content)
    
    layout_url = f"/api/uploads/{filename}"
    await db.floors.update_one({"id": floor_id}, {"$set": {"layout_image_url": layout_url}})
    
    return {"message": "Layout image uploaded", "layout_image_url": layout_url}

@api_router.delete("/floors/{floor_id}/layout")
async def delete_floor_layout(floor_id: str, current_user: dict = Depends(require_admin)):
    floor = await db.floors.find_one({"id": floor_id}, {"_id": 0})
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")
    
    await db.floors.update_one({"id": floor_id}, {"$set": {"layout_image_url": None}})
    return {"message": "Layout image removed"}

@api_router.get("/uploads/{filename}")
async def serve_upload(filename: str):
    filepath = UPLOAD_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    ext = filename.split('.')[-1].lower()
    content_types = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
    content_type = content_types.get(ext, "application/octet-stream")
    
    return Response(content=filepath.read_bytes(), media_type=content_type)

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
    
    result = []
    for res in reservations:
        slot = await db.parking_slots.find_one({"id": res["slot_id"]}, {"_id": 0})
        floor = await db.floors.find_one({"id": res["floor_id"]}, {"_id": 0}) if res.get("floor_id") else None
        building = await db.buildings.find_one({"id": res["building_id"]}, {"_id": 0})
        vehicle = await db.vehicles.find_one({"id": res["vehicle_id"]}, {"_id": 0})
        user = await db.users.find_one({"id": res["user_id"]}, {"_id": 0, "password": 0})
        
        result.append(ReservationResponse(
            id=res["id"],
            user_id=res["user_id"],
            slot_id=res["slot_id"],
            vehicle_id=res["vehicle_id"],
            building_id=res["building_id"],
            floor_id=res.get("floor_id", ""),
            date=res["date"],
            start_time=res["start_time"],
            end_time=res["end_time"],
            status=res["status"],
            booking_type=res.get("booking_type", "daily"),
            created_at=res["created_at"],
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None,
            photo_url=res.get("photo_url"),
            qr_code=res.get("qr_code"),
            no_show_reported=res.get("no_show_reported", False),
            reason=res.get("reason")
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
    
    # Validate dates
    if not reservation.dates or len(reservation.dates) == 0:
        raise HTTPException(status_code=400, detail="At least one date is required")
    if len(reservation.dates) > 7:
        raise HTTPException(status_code=400, detail="Maximum 7 dates allowed per booking")
    
    # Get slot info
    slot = await db.parking_slots.find_one({"id": reservation.slot_id}, {"_id": 0})
    if not slot:
        raise HTTPException(status_code=404, detail="Parking slot not found")
    
    booking_building_id = slot["building_id"]
    user_main_building = current_user.get("main_building")
    user_tags = current_user.get("tags", [])
    is_vip = "vip" in user_tags or "group_head" in user_tags
    is_external_booking = user_main_building and booking_building_id != user_main_building
    
    # Enforce booking rules for non-admin, non-VIP users
    if current_user["role"] != UserRole.ADMIN:
        # Check zone access
        user_zones = await db.zones.find({"user_ids": current_user["id"]}, {"_id": 0}).to_list(100)
        zone_building_ids = set()
        for z in user_zones:
            for bid in z.get("building_ids", []):
                zone_building_ids.add(bid)
        
        # Also allow booking in main building
        if user_main_building:
            zone_building_ids.add(user_main_building)
        
        # If user has zone assignments, check access
        if zone_building_ids and booking_building_id not in zone_building_ids:
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this building's zone. Please contact your administrator."
            )
        
        # External booking rules (booking outside main building)
        if is_external_booking and not is_vip:
            if len(reservation.dates) > 1:
                raise HTTPException(
                    status_code=400,
                    detail="Booking outside your main building is limited to a single day only."
                )
            if not reservation.reason or not reservation.reason.strip():
                raise HTTPException(
                    status_code=400,
                    detail="A reason is required when booking outside your main building."
                )
    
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
    
    if new_end <= new_start:
        raise HTTPException(status_code=400, detail="End time must be after start time")
    
    created_reservations = []
    
    for booking_date in reservation.dates:
        # Validate date format
        try:
            datetime.strptime(booking_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid date format: {booking_date}")
        
        # Check if slot is available for the date
        existing_slot_check = await db.reservations.find_one({
            "slot_id": reservation.slot_id,
            "date": booking_date,
            "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
        })
        if existing_slot_check:
            if len(reservation.dates) > 1:
                continue  # Skip unavailable dates in multi-date booking
            else:
                raise HTTPException(status_code=400, detail=f"Slot already reserved for {booking_date}")
        
        # Check for user overlap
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
            if len(reservation.dates) > 1:
                continue
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"You already have a booking that overlaps with this time on {booking_date}."
                )
        
        reservation_id = str(uuid.uuid4())
        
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
            "booking_type": "daily",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "photo_url": None,
            "qr_code": qr_code_base64,
            "no_show_reported": False,
            "reason": reservation.reason
        }
        
        await db.reservations.insert_one(res_doc)
        
        created_reservations.append(ReservationResponse(
            id=reservation_id,
            user_id=current_user["id"],
            slot_id=reservation.slot_id,
            vehicle_id=reservation.vehicle_id,
            building_id=slot["building_id"],
            floor_id=slot["floor_id"],
            date=booking_date,
            start_time=reservation.start_time,
            end_time=reservation.end_time,
            status=ReservationStatus.PENDING,
            booking_type="daily",
            created_at=res_doc["created_at"],
            slot_label=slot["label"],
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"],
            user_name=f"{current_user['first_name']} {current_user['last_name']}",
            qr_code=qr_code_base64,
            no_show_reported=False,
            reason=reservation.reason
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
        await db.reservations.update_one({"id": reservation_id}, {"$set": {"qr_code": qr_code}})
    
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
    return {"message": "Reservation cancelled"}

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
    return {"message": "Reservation confirmed"}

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
    return {"message": "Reservation confirmed"}

# ====================== NO-SHOW REPORTING ======================
@api_router.post("/attendant/reservations/{reservation_id}/report-no-show")
async def report_no_show(reservation_id: str, current_user: dict = Depends(require_attendant)):
    reservation = await db.reservations.find_one({"id": reservation_id}, {"_id": 0})
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    
    if reservation["status"] not in [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]:
        raise HTTPException(status_code=400, detail=f"Cannot report no-show for a {reservation['status']} reservation")
    
    await db.reservations.update_one(
        {"id": reservation_id},
        {"$set": {
            "no_show_reported": True,
            "status": ReservationStatus.NO_SHOW
        }}
    )
    return {"message": "No-show reported", "reservation_id": reservation_id}

# ====================== ZONE MANAGEMENT (REWORKED) ======================
@api_router.get("/zones", response_model=List[ZoneResponse])
async def get_zones(current_user: dict = Depends(require_admin)):
    zones = await db.zones.find({}, {"_id": 0}).to_list(100)
    return [ZoneResponse(
        id=z["id"],
        name=z["name"],
        building_ids=z.get("building_ids", [z["building_id"]] if z.get("building_id") else []),
        user_ids=z.get("user_ids", z.get("assigned_users", [])),
        created_at=z["created_at"]
    ) for z in zones]

@api_router.post("/zones", response_model=ZoneResponse)
async def create_zone(zone: ZoneCreate, current_user: dict = Depends(require_admin)):
    zone_id = str(uuid.uuid4())
    zone_doc = {
        "id": zone_id,
        "name": zone.name,
        "building_ids": zone.building_ids,
        "user_ids": zone.user_ids,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.zones.insert_one(zone_doc)
    return ZoneResponse(**zone_doc)

class ZoneUpdate(BaseModel):
    name: Optional[str] = None
    building_ids: Optional[List[str]] = None
    user_ids: Optional[List[str]] = None

@api_router.put("/zones/{zone_id}", response_model=ZoneResponse)
async def update_zone(zone_id: str, update: ZoneUpdate, current_user: dict = Depends(require_admin)):
    zone = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    
    update_data = {}
    if update.name is not None:
        update_data["name"] = update.name
    if update.building_ids is not None:
        update_data["building_ids"] = update.building_ids
    if update.user_ids is not None:
        update_data["user_ids"] = update.user_ids
    
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    await db.zones.update_one({"id": zone_id}, {"$set": update_data})
    updated = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    return ZoneResponse(
        id=updated["id"],
        name=updated["name"],
        building_ids=updated.get("building_ids", []),
        user_ids=updated.get("user_ids", []),
        created_at=updated["created_at"]
    )

@api_router.delete("/zones/{zone_id}")
async def delete_zone(zone_id: str, current_user: dict = Depends(require_admin)):
    zone = await db.zones.find_one({"id": zone_id}, {"_id": 0})
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    await db.zones.delete_one({"id": zone_id})
    return {"message": "Zone deleted"}

@api_router.get("/zones/user-buildings")
async def get_user_building_assignments(current_user: dict = Depends(get_current_user)):
    zones = await db.zones.find(
        {"user_ids": current_user["id"]},
        {"_id": 0}
    ).to_list(100)
    
    building_ids = set()
    for z in zones:
        for bid in z.get("building_ids", []):
            building_ids.add(bid)
    
    # Include main building
    if current_user.get("main_building"):
        building_ids.add(current_user["main_building"])
    
    zone_responses = [ZoneResponse(
        id=z["id"],
        name=z["name"],
        building_ids=z.get("building_ids", []),
        user_ids=z.get("user_ids", []),
        created_at=z["created_at"]
    ) for z in zones]
    
    return {"building_ids": list(building_ids), "zones": zone_responses}

# ====================== PARKING CONFIG ======================
@api_router.get("/parking-config/{building_id}", response_model=ParkingConfigResponse)
async def get_parking_config(building_id: str, current_user: dict = Depends(get_current_user)):
    config = await db.parking_configs.find_one({"building_id": building_id}, {"_id": 0})
    if not config:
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
        await db.parking_configs.update_one({"building_id": config.building_id}, {"$set": config_doc})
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
    
    reservations = await db.reservations.find(query, {"_id": 0}).to_list(10000)
    
    total_reservations = len(reservations)
    confirmed = len([r for r in reservations if r["status"] == ReservationStatus.CONFIRMED])
    cancelled = len([r for r in reservations if r["status"] == ReservationStatus.CANCELLED])
    pending = len([r for r in reservations if r["status"] == ReservationStatus.PENDING])
    no_shows = len([r for r in reservations if r.get("no_show_reported", False)])
    
    buildings_count = await db.buildings.count_documents({})
    total_slots = await db.parking_slots.count_documents({})
    total_users = await db.users.count_documents({"role": UserRole.USER})
    
    daily_stats = {}
    for res in reservations:
        date = res["date"]
        if date not in daily_stats:
            daily_stats[date] = {"date": date, "total": 0, "confirmed": 0, "cancelled": 0, "no_shows": 0}
        daily_stats[date]["total"] += 1
        if res["status"] == ReservationStatus.CONFIRMED:
            daily_stats[date]["confirmed"] += 1
        elif res["status"] == ReservationStatus.CANCELLED:
            daily_stats[date]["cancelled"] += 1
        if res.get("no_show_reported"):
            daily_stats[date]["no_shows"] += 1
    
    building_stats = {}
    for res in reservations:
        bid = res["building_id"]
        if bid not in building_stats:
            b = await db.buildings.find_one({"id": bid}, {"_id": 0})
            building_stats[bid] = {
                "building_id": bid,
                "building_name": b["name"] if b else "Unknown",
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
            "no_shows": no_shows,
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
        
        query = {}
        if building_id:
            query["building_id"] = building_id
        
        reservations = await db.reservations.find(query, {"_id": 0}).to_list(1000)
        buildings = await db.buildings.find({}, {"_id": 0}).to_list(100)
        total_slots = await db.parking_slots.count_documents({})
        total_users = await db.users.count_documents({"role": UserRole.USER})
        
        confirmed_count = len([r for r in reservations if r["status"] == ReservationStatus.CONFIRMED])
        cancelled_count = len([r for r in reservations if r["status"] == ReservationStatus.CANCELLED])
        no_show_count = len([r for r in reservations if r.get("no_show_reported", False)])
        
        data_summary = f"""
        Parking System Data:
        - Total Buildings: {len(buildings)}
        - Total Parking Slots: {total_slots}
        - Total Users: {total_users}
        - Total Reservations: {len(reservations)}
        - Confirmed: {confirmed_count}
        - Cancelled: {cancelled_count}
        - No-Shows: {no_show_count}
        - Occupancy Rate: {round((confirmed_count / total_slots * 100) if total_slots > 0 else 0, 2)}%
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
    
    reserved_slot_ids = set()
    reservations = await db.reservations.find({
        "building_id": building_id,
        "date": date,
        "status": {"$in": [ReservationStatus.PENDING, ReservationStatus.CONFIRMED]}
    }, {"_id": 0}).to_list(1000)
    
    for res in reservations:
        reserved_slot_ids.add(res["slot_id"])
    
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
            id=res["id"],
            user_id=res["user_id"],
            slot_id=res["slot_id"],
            vehicle_id=res["vehicle_id"],
            building_id=res["building_id"],
            floor_id=res.get("floor_id", ""),
            date=res["date"],
            start_time=res["start_time"],
            end_time=res["end_time"],
            status=res["status"],
            booking_type=res.get("booking_type", "daily"),
            created_at=res["created_at"],
            slot_label=slot["label"] if slot else None,
            floor_label=floor["label"] if floor else None,
            building_name=building["name"] if building else None,
            vehicle_plate=vehicle["plate_number"] if vehicle else None,
            user_name=f"{user['first_name']} {user['last_name']}" if user else None,
            photo_url=res.get("photo_url"),
            qr_code=res.get("qr_code"),
            no_show_reported=res.get("no_show_reported", False),
            reason=res.get("reason")
        ))
    
    return result

# ====================== ROOT ======================
@api_router.get("/")
async def root():
    return {"message": "Cebuana Lhuillier Parking API", "version": "2.0.0"}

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
