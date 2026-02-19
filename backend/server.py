from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, status, Request, Cookie
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import Response, JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import List, Optional, Dict, Any
import uuid
import secrets
import asyncio
import hashlib
from datetime import datetime, timezone, timedelta
import jwt
from passlib.context import CryptContext
import pandas as pd
import io
import base64
from enum import Enum
import qrcode
from io import BytesIO
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Security constants
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_TAGS = {'vip', 'group_head'}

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

# Security - auto_error=False allows cookie-only auth
security = HTTPBearer(auto_error=False)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

# Create the main app
app = FastAPI(title="Cebuana Lhuillier Parking API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Health check - MUST be registered immediately after app creation
@app.get("/health")
async def health_check():
    return {"status": "healthy"}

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
    password: str = Field(..., min_length=8)
    first_name: str
    last_name: str
    company: Optional[str] = None
    role: UserRole = UserRole.USER
    assigned_buildings: List[str] = []
    main_building: Optional[str] = None
    tags: List[str] = []

    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain an uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain a lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain a digit')
        return v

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
    must_change_password: bool = False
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
    qr_token: Optional[str] = None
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
    no_show_release_enabled: bool = False
    no_show_release_minutes: int = 30

class ParkingConfigResponse(BaseModel):
    id: str
    building_id: str
    release_time: str
    default_start_time: str
    default_end_time: str
    booking_window_days: int
    no_show_release_enabled: bool = False
    no_show_release_minutes: int = 30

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

def generate_device_fingerprint(request: Request) -> str:
    """Generate a fingerprint from the request's User-Agent to bind sessions to a device."""
    ua = request.headers.get("user-agent", "unknown")
    return hashlib.sha256(ua.encode()).hexdigest()[:16]

COOKIE_NAME = "access_token"
COOKIE_MAX_AGE = JWT_EXPIRATION_HOURS * 3600
IS_SECURE = True  # Always true for production HTTPS

def set_auth_cookie(response: Response, token: str):
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=IS_SECURE,
        samesite="none",
        max_age=COOKIE_MAX_AGE,
        path="/",
    )

def clear_auth_cookie(response: Response):
    response.delete_cookie(key=COOKIE_NAME, path="/", httponly=True, secure=IS_SECURE, samesite="none")

async def get_current_user(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    token = None
    # Prefer cookie token over header for security
    cookie_token = request.cookies.get(COOKIE_NAME)
    if cookie_token:
        token = cookie_token
    elif credentials:
        token = credentials.credentials

    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        session_id = payload.get("sid")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        # Validate device fingerprint
        token_fp = payload.get("fp")
        if token_fp:
            current_fp = generate_device_fingerprint(request)
            if token_fp != current_fp:
                raise HTTPException(status_code=401, detail="Session invalid: device mismatch")
        
        # Validate session is still active (allows server-side revocation)
        if session_id:
            session = await db.sessions.find_one({"id": session_id, "user_id": user_id, "revoked": {"$ne": True}})
            if not session:
                raise HTTPException(status_code=401, detail="Session has been revoked")
        
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "password": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        if user.get("is_blocked"):
            raise HTTPException(status_code=403, detail="Your account has been blocked. Please contact your administrator.")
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
def generate_qr_token() -> str:
    """Generate a short, unique token for QR code lookup."""
    return secrets.token_urlsafe(16)

def generate_qr_code_image(qr_token: str) -> str:
    """Generate QR code containing only the lookup token. Returns base64 data URI."""
    frontend_url = os.environ.get('CORS_ORIGINS', '').split(',')[0].strip()
    qr_content = f"{frontend_url}/scan/{qr_token}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_content)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="#08263e", back_color="white")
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

    slots_list = await db.parking_slots.find({"id": {"$in": slot_ids}}, {"_id": 0}).to_list(len(slot_ids))
    floors_list = await db.floors.find({"id": {"$in": floor_ids}}, {"_id": 0}).to_list(len(floor_ids)) if floor_ids else []
    buildings_list = await db.buildings.find({"id": {"$in": building_ids}}, {"_id": 0}).to_list(len(building_ids))
    vehicles_list = await db.vehicles.find({"id": {"$in": vehicle_ids}}, {"_id": 0}).to_list(len(vehicle_ids))
    users_list = await db.users.find({"id": {"$in": user_ids}}, {"_id": 0, "password": 0}).to_list(len(user_ids))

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
            qr_token=res.get("qr_token"),
            no_show_reported=res.get("no_show_reported", False),
            reason=res.get("reason")
        ))
    return result

# ====================== AUTH ROUTES ======================
@api_router.post("/auth/register")
@limiter.limit("3/minute")
async def register(request: Request, user_data: UserCreate):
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
    
    response = JSONResponse(content=TokenResponse(access_token=token, user=user_response).model_dump())
    set_auth_cookie(response, token)
    return response

@api_router.post("/auth/login")
@limiter.limit("5/minute")
async def login(request: Request, credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Generate device fingerprint and session
    fingerprint = generate_device_fingerprint(request)
    session_id = str(uuid.uuid4())
    await db.sessions.insert_one({
        "id": session_id,
        "user_id": user["id"],
        "fingerprint": fingerprint,
        "user_agent": request.headers.get("user-agent", ""),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "revoked": False
    })
    
    token = create_access_token({"sub": user["id"], "role": user["role"], "fp": fingerprint, "sid": session_id})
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
        must_change_password=user.get("must_change_password", False),
        created_at=user["created_at"]
    )
    
    response = JSONResponse(content=TokenResponse(access_token=token, user=user_response).model_dump())
    set_auth_cookie(response, token)
    return response

# VULN 3 fix: Minimal response model for /auth/me — no email/PII
class AuthMeResponse(BaseModel):
    id: str
    first_name: str
    last_name: str
    role: UserRole
    assigned_buildings: List[str] = []
    main_building: Optional[str] = None
    tags: List[str] = []
    is_blocked: bool = False
    must_change_password: bool = False

@api_router.get("/auth/me", response_model=AuthMeResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return AuthMeResponse(
        id=current_user["id"],
        first_name=current_user["first_name"],
        last_name=current_user["last_name"],
        role=current_user["role"],
        assigned_buildings=current_user.get("assigned_buildings", []),
        main_building=current_user.get("main_building"),
        tags=current_user.get("tags", []),
        is_blocked=current_user.get("is_blocked", False),
        must_change_password=current_user.get("must_change_password", False),
    )

@api_router.post("/auth/logout")
async def logout(request: Request):
    # Revoke the current session - check both cookie and Authorization header
    token = request.cookies.get(COOKIE_NAME)
    
    # Also check Authorization header for Bearer token
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    
    if token:
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            session_id = payload.get("sid")
            if session_id:
                await db.sessions.update_one({"id": session_id}, {"$set": {"revoked": True}})
        except Exception:
            pass
    response = JSONResponse(content={"message": "Logged out"})
    clear_auth_cookie(response)
    return response

class ChangePasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8)

    @field_validator('new_password')
    @classmethod
    def validate_new_password(cls, v):
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain an uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain a lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain a digit')
        return v

@api_router.post("/auth/change-password")
async def change_password(data: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"password": hash_password(data.new_password), "must_change_password": False}}
    )
    return {"message": "Password changed successfully"}

class AdminResetPasswordRequest(BaseModel):
    password: str = Field(..., min_length=8)

@api_router.put("/users/{user_id}/reset-password")
async def admin_reset_password(user_id: str, data: AdminResetPasswordRequest, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"password": hash_password(data.password), "must_change_password": True}}
    )
    return {"message": "Password reset. User will be prompted to change on next login."}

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
        must_change_password=u.get("must_change_password", False),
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
        "must_change_password": True,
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
        must_change_password=True,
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
        must_change_password=result.get("must_change_password", False),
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
    invalid = set(data.tags) - ALLOWED_TAGS
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid tags: {invalid}. Allowed: {ALLOWED_TAGS}")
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
    
    return await batch_enrich_reservations(reservations)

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
                    "must_change_password": True,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
                await db.users.insert_one(user_doc)
                created += 1
            except Exception as e:
                errors.append(f"Row {idx}: processing error")
        
        return {
            "message": "Bulk upload complete",
            "created": created,
            "skipped": skipped,
            "errors": errors[:10]
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Failed to process upload file. Ensure it is a valid CSV or Excel file.")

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
    
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Allowed formats: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}")
    
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 10MB)")
    
    safe_filename = f"floor_{re.sub(r'[^a-zA-Z0-9_-]', '', floor_id)}.{ext}"
    filepath = UPLOAD_DIR / safe_filename
    
    with open(filepath, "wb") as f:
        f.write(content)
    
    layout_url = f"/api/uploads/{safe_filename}"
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
    safe_name = re.sub(r'[^a-zA-Z0-9._-]', '', filename)
    if not safe_name or '..' in safe_name:
        raise HTTPException(status_code=400, detail="Invalid filename")
    filepath = UPLOAD_DIR / safe_name
    if not filepath.resolve().is_relative_to(UPLOAD_DIR.resolve()):
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    ext = safe_name.rsplit('.', 1)[-1].lower() if '.' in safe_name else ''
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail="File type not allowed")
    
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
    
    return await batch_enrich_reservations(reservations)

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
        qr_token = generate_qr_token()
        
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
            "qr_token": qr_token,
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
            qr_token=qr_token,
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
    
    # Ensure reservation has a qr_token (backfill for old reservations)
    qr_token = reservation.get("qr_token")
    if not qr_token:
        qr_token = generate_qr_token()
        await db.reservations.update_one({"id": reservation_id}, {"$set": {"qr_token": qr_token}})
    
    # Generate QR code image on-demand (not stored in DB)
    qr_code_image = generate_qr_code_image(qr_token)
    
    return {"qr_code": qr_code_image, "qr_token": qr_token, "reservation_id": reservation_id}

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

# ====================== QR SCAN LOOKUP ======================
@api_router.get("/scan/{qr_token}")
async def scan_qr_lookup(qr_token: str):
    """Public endpoint for QR code scan — returns reservation details by qr_token."""
    reservation = await db.reservations.find_one({"qr_token": qr_token}, {"_id": 0})
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    
    slot = await db.parking_slots.find_one({"id": reservation["slot_id"]}, {"_id": 0})
    floor = await db.floors.find_one({"id": reservation.get("floor_id")}, {"_id": 0})
    building = await db.buildings.find_one({"id": reservation["building_id"]}, {"_id": 0})
    vehicle = await db.vehicles.find_one({"id": reservation["vehicle_id"]}, {"_id": 0})
    user = await db.users.find_one({"id": reservation["user_id"]}, {"_id": 0, "password": 0})
    
    return {
        "reservation_id": reservation["id"],
        "date": reservation["date"],
        "start_time": reservation["start_time"],
        "end_time": reservation["end_time"],
        "status": reservation["status"],
        "slot_label": slot["label"] if slot else None,
        "floor_label": floor["label"] if floor else None,
        "building_name": building["name"] if building else None,
        "vehicle_plate": vehicle["plate_number"] if vehicle else None,
        "user_name": f"{user['first_name']} {user['last_name']}" if user else None,
        "no_show_reported": reservation.get("no_show_reported", False),
    }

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
    
    # Increment user no_show_count
    await db.users.update_one({"id": reservation["user_id"]}, {"$inc": {"no_show_count": 1}})
    
    # Create notification for the user
    building = await db.buildings.find_one({"id": reservation.get("building_id")}, {"_id": 0, "name": 1})
    building_name = building["name"] if building else "Unknown"
    await create_notification(
        user_id=reservation["user_id"],
        title="No-Show Reported",
        message=f"Your reservation at {building_name} on {reservation['date']} ({reservation['start_time']} - {reservation['end_time']}) was marked as a no-show by the parking attendant.",
        notification_type="no_show"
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
            booking_window_days=7,
            no_show_release_enabled=False,
            no_show_release_minutes=30
        )
    return ParkingConfigResponse(**{
        "id": config.get("id", "default"),
        "building_id": config.get("building_id", building_id),
        "release_time": config.get("release_time", "06:00"),
        "default_start_time": config.get("default_start_time", "08:00"),
        "default_end_time": config.get("default_end_time", "18:00"),
        "booking_window_days": config.get("booking_window_days", 7),
        "no_show_release_enabled": config.get("no_show_release_enabled", False),
        "no_show_release_minutes": config.get("no_show_release_minutes", 30)
    })

@api_router.post("/parking-config", response_model=ParkingConfigResponse)
async def save_parking_config(config: ParkingConfigCreate, current_user: dict = Depends(require_admin)):
    existing = await db.parking_configs.find_one({"building_id": config.building_id})
    
    config_doc = {
        "id": existing["id"] if existing else str(uuid.uuid4()),
        "building_id": config.building_id,
        "release_time": config.release_time,
        "default_start_time": config.default_start_time,
        "default_end_time": config.default_end_time,
        "booking_window_days": config.booking_window_days,
        "no_show_release_enabled": config.no_show_release_enabled,
        "no_show_release_minutes": config.no_show_release_minutes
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
    building_id: Optional[str] = None,
    current_user: dict = Depends(require_attendant)
):
    if not date:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    query = {"date": date}
    assigned = current_user.get("assigned_buildings", [])
    if current_user["role"] == UserRole.ATTENDANT and assigned:
        if building_id and building_id in assigned:
            query["building_id"] = building_id
        else:
            query["building_id"] = {"$in": assigned}
    elif building_id:
        query["building_id"] = building_id
    
    reservations = await db.reservations.find(query, {"_id": 0}).to_list(1000)
    
    return await batch_enrich_reservations(reservations)

@api_router.get("/attendant/buildings")
async def get_attendant_buildings(current_user: dict = Depends(require_attendant)):
    assigned = current_user.get("assigned_buildings", [])
    if assigned:
        buildings = await db.buildings.find({"id": {"$in": assigned}}, {"_id": 0}).to_list(100)
    else:
        buildings = await db.buildings.find({}, {"_id": 0}).to_list(100)
    return [{"id": b["id"], "name": b["name"]} for b in buildings]

# ====================== IN-APP NOTIFICATIONS ======================
@api_router.get("/notifications")
async def get_notifications(current_user: dict = Depends(get_current_user)):
    notifications = await db.notifications.find(
        {"user_id": current_user["id"]}, {"_id": 0}
    ).sort("created_at", -1).to_list(50)
    return notifications

@api_router.get("/notifications/unread-count")
async def get_unread_count(current_user: dict = Depends(get_current_user)):
    count = await db.notifications.count_documents({"user_id": current_user["id"], "read": False})
    return {"count": count}

@api_router.put("/notifications/read-all")
async def mark_all_notifications_read(current_user: dict = Depends(get_current_user)):
    await db.notifications.update_many(
        {"user_id": current_user["id"], "read": False},
        {"$set": {"read": True}}
    )
    return {"message": "All notifications marked as read"}

@api_router.put("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict = Depends(get_current_user)):
    await db.notifications.update_one(
        {"id": notification_id, "user_id": current_user["id"]},
        {"$set": {"read": True}}
    )
    return {"message": "Notification marked as read"}

async def create_notification(user_id: str, title: str, message: str, notification_type: str = "info"):
    """Helper to create an in-app notification."""
    notification = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": title,
        "message": message,
        "type": notification_type,
        "read": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.notifications.insert_one(notification)
    logger.info(f"Created notification for user {user_id}: {title} (inserted_id: {result.inserted_id})")

# ====================== AUTO NO-SHOW BACKGROUND TASK ======================
async def auto_mark_no_shows():
    """Background task: marks pending reservations as no-show after their end_time, creates notifications, and releases slots if configured."""
    while True:
        try:
            now = datetime.now(timezone.utc)
            today_str = now.strftime("%Y-%m-%d")
            current_time = now.strftime("%H:%M")

            # Find pending reservations where the date has passed, OR date is today and end_time has passed
            past_date_query = {
                "status": ReservationStatus.PENDING,
                "date": {"$lt": today_str}
            }
            same_day_query = {
                "status": ReservationStatus.PENDING,
                "date": today_str,
                "end_time": {"$lte": current_time}
            }

            # Get reservations before updating so we can create notifications
            past_reservations = await db.reservations.find(past_date_query, {"_id": 0}).to_list(1000)
            today_reservations = await db.reservations.find(same_day_query, {"_id": 0}).to_list(1000)

            all_no_shows = past_reservations + today_reservations

            if all_no_shows:
                # Batch update to no_show
                ids = [r["id"] for r in all_no_shows]
                await db.reservations.update_many(
                    {"id": {"$in": ids}},
                    {"$set": {"status": ReservationStatus.NO_SHOW, "no_show_reported": True}}
                )

                # Create notifications and increment no_show_count for each user
                for res in all_no_shows:
                    building = await db.buildings.find_one({"id": res.get("building_id")}, {"_id": 0, "name": 1})
                    building_name = building["name"] if building else "Unknown"
                    await create_notification(
                        user_id=res["user_id"],
                        title="Reservation Marked as No-Show",
                        message=f"Your reservation at {building_name} on {res['date']} ({res.get('start_time', '')} - {res.get('end_time', '')}) was automatically marked as a no-show because it was not confirmed.",
                        notification_type="no_show"
                    )
                    await db.users.update_one({"id": res["user_id"]}, {"$inc": {"no_show_count": 1}})

                logger.info(f"Auto no-show: marked {len(all_no_shows)} reservations and sent notifications")

            # --- Slot Release: release parking slots for no-show reservations based on config ---
            no_show_reservations = await db.reservations.find(
                {"status": ReservationStatus.NO_SHOW, "slot_released": {"$ne": True}, "date": {"$lte": today_str}},
                {"_id": 0}
            ).to_list(1000)

            for res in no_show_reservations:
                config = await db.parking_configs.find_one({"building_id": res.get("building_id")}, {"_id": 0})
                if config and config.get("no_show_release_enabled"):
                    release_minutes = config.get("no_show_release_minutes", 30)
                    # Check if enough time has passed since the reservation's end_time
                    res_date = res.get("date", today_str)
                    res_end = res.get("end_time", "23:59")
                    try:
                        end_dt = datetime.strptime(f"{res_date} {res_end}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
                        if now >= end_dt + timedelta(minutes=release_minutes):
                            # Release the slot
                            if res.get("slot_id"):
                                await db.parking_slots.update_one(
                                    {"id": res["slot_id"]},
                                    {"$set": {"status": "available"}}
                                )
                            await db.reservations.update_one(
                                {"id": res["id"]},
                                {"$set": {"slot_released": True}}
                            )
                            logger.info(f"Auto-released slot {res.get('slot_id')} from no-show reservation {res['id']}")
                    except Exception:
                        pass

        except Exception as e:
            logger.error(f"Auto no-show task error: {e}")

        await asyncio.sleep(300)  # Run every 5 minutes

@app.on_event("startup")
async def start_background_tasks():
    asyncio.create_task(auto_mark_no_shows())
    # Ensure default admin exists
    try:
        admin = await db.users.find_one({"role": "admin"}, {"_id": 0})
        if not admin:
            admin_doc = {
                "id": str(uuid.uuid4()),
                "email": "admin.test@cebuana.com",
                "password": hash_password("Test123!"),
                "first_name": "Admin",
                "last_name": "User",
                "company": "Cebuana Lhuillier",
                "role": "admin",
                "is_blocked": False,
                "assigned_buildings": [],
                "main_building": None,
                "tags": [],
                "must_change_password": False,
                "no_show_count": 0,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
            await db.users.insert_one(admin_doc)
            logger.info("Default admin account created: admin.test@cebuana.com")
    except Exception as e:
        logger.error(f"Failed to seed admin account: {e}")

# ====================== USER BOOKING STATS ======================
@api_router.get("/reservations/stats")
async def get_user_booking_stats(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    reservations = await db.reservations.find({"user_id": user_id}, {"_id": 0, "status": 1, "no_show_reported": 1}).to_list(10000)

    stats = {
        "total": len(reservations),
        "pending": 0,
        "confirmed": 0,
        "cancelled": 0,
        "completed": 0,
        "no_show": 0,
    }
    for r in reservations:
        s = r.get("status", "pending")
        if s in stats:
            stats[s] += 1

    return stats

# ====================== DOWNLOAD TEMPLATES ======================
@api_router.get("/templates/users")
async def download_users_template(current_user: dict = Depends(require_admin)):
    csv_content = "email,first_name,last_name,company,role\njuan.delacruz@cebuana.com,Juan,Dela Cruz,Cebuana Lhuillier,user\nmaria.santos@cebuana.com,Maria,Santos,Cebuana Lhuillier,attendant\n"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=users_template.csv"})

@api_router.get("/templates/buildings")
async def download_buildings_template(current_user: dict = Depends(require_admin)):
    csv_content = "building_name,floor_label,slot_labels\nCL Tower Makati,1F,\"A1,A2,A3,A4,A5\"\nCL Tower Makati,2F,\"B1,B2,B3,B4,B5\"\nMain Office,GF,\"P1,P2,P3,P4\"\n"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=buildings_template.csv"})

@api_router.get("/templates/zones")
async def download_zones_template(current_user: dict = Depends(require_admin)):
    csv_content = "zone_name,building_names\nMetro Manila Zone,\"CL Tower Makati,Main Office\"\nVisayas Zone,\"Cebu Branch,Iloilo Branch\"\n"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=zones_template.csv"})

# ====================== SITE CONTENT MANAGEMENT ======================
class SiteContentUpdate(BaseModel):
    heading_line1: Optional[str] = None
    heading_highlight: Optional[str] = None
    heading_line3: Optional[str] = None
    description: Optional[str] = None
    badge1_text: Optional[str] = None
    badge2_text: Optional[str] = None
    announcement: Optional[str] = None

@api_router.get("/site-content")
async def get_site_content():
    content = await db.site_content.find_one({"key": "login_page"}, {"_id": 0})
    if not content:
        return {
            "heading_line1": "Reserve Your",
            "heading_highlight": "Parking Spot",
            "heading_line3": "with Ease",
            "description": "Seamlessly book, manage, and track your parking reservations across all Cebuana Lhuillier buildings.",
            "badge1_text": "Multiple Buildings",
            "badge2_text": "Secure Access",
            "announcement": ""
        }
    return {k: v for k, v in content.items() if k != "key"}

@api_router.put("/admin/site-content")
async def update_site_content(data: SiteContentUpdate, current_user: dict = Depends(require_admin)):
    update_data = {k: v for k, v in data.dict().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    update_data["key"] = "login_page"
    await db.site_content.update_one(
        {"key": "login_page"},
        {"$set": update_data},
        upsert=True
    )
    return {"message": "Site content updated"}

# ====================== ROOT ======================
@api_router.get("/")
async def root():
    return {"message": "Cebuana Lhuillier Parking API", "version": "2.0.0"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
