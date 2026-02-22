import uuid
import io
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
import pandas as pd

from database import db
from config import ALLOWED_TAGS
from auth.security import hash_password, get_current_user, require_admin
from models import (
    UserBase, UserCreate, UserResponse, AdminResetPasswordRequest,
    AssignMainBuildingRequest, UpdateTagsRequest, UserRole, ReservationStatus,
    BulkSetMainBuildingRequest, BulkAssignZoneRequest,
)
from services.reservations import batch_enrich_reservations

router = APIRouter()


@router.get("/users", response_model=List[UserResponse])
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
        default_start_time=u.get("default_start_time"),
        default_end_time=u.get("default_end_time"),
        created_at=u["created_at"],
        updated_at=u.get("updated_at"),
    ) for u in users]


@router.post("/users", response_model=UserResponse)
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
        "default_start_time": user_data.default_start_time,
        "default_end_time": user_data.default_end_time,
        "is_blocked": False,
        "must_change_password": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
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
        default_start_time=user_data.default_start_time,
        default_end_time=user_data.default_end_time,
        must_change_password=True,
        created_at=user_doc["created_at"],
    )


@router.put("/users/{user_id}", response_model=UserResponse)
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
        "default_start_time": user_data.default_start_time,
        "default_end_time": user_data.default_end_time,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await db.users.find_one_and_update(
        {"id": user_id},
        {"$set": update_data},
        return_document=True,
        projection={"_id": 0, "password": 0},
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
        default_start_time=result.get("default_start_time"),
        default_end_time=result.get("default_end_time"),
        created_at=result["created_at"],
    )


@router.delete("/users/{user_id}")
async def delete_user(user_id: str, current_user: dict = Depends(require_admin)):
    result = await db.users.delete_one({"id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deleted"}


@router.put("/users/{user_id}/block")
async def block_user(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user["role"] == UserRole.ADMIN:
        raise HTTPException(status_code=400, detail="Cannot block an admin user")
    await db.users.update_one({"id": user_id}, {"$set": {"is_blocked": True}})
    return {"message": "User blocked", "user_id": user_id}


@router.put("/users/{user_id}/unblock")
async def unblock_user(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one({"id": user_id}, {"$set": {"is_blocked": False}})
    return {"message": "User unblocked", "user_id": user_id}


@router.put("/users/{user_id}/main-building")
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


@router.put("/users/{user_id}/tags")
async def update_user_tags(user_id: str, data: UpdateTagsRequest, current_user: dict = Depends(require_admin)):
    invalid = set(data.tags) - ALLOWED_TAGS
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid tags: {invalid}. Allowed: {ALLOWED_TAGS}")
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one({"id": user_id}, {"$set": {"tags": data.tags}})
    return {"message": "Tags updated", "user_id": user_id, "tags": data.tags}


@router.put("/users/{user_id}/reset-password")
async def admin_reset_password(user_id: str, data: AdminResetPasswordRequest, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"password": hash_password(data.password), "must_change_password": True}},
    )
    return {"message": "Password reset. User will be prompted to change on next login."}


@router.get("/admin/reservations")
async def get_admin_reservations(
    building_id: Optional[str] = None,
    date: Optional[str] = None,
    status: Optional[str] = None,
    user_id: Optional[str] = None,
    current_user: dict = Depends(require_admin),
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


@router.put("/admin/reservations/{reservation_id}/cancel")
async def admin_cancel_reservation(reservation_id: str, current_user: dict = Depends(require_admin)):
    reservation = await db.reservations.find_one({"id": reservation_id}, {"_id": 0})
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation["status"] in [ReservationStatus.CANCELLED, ReservationStatus.COMPLETED]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel a {reservation['status']} reservation")

    await db.reservations.update_one(
        {"id": reservation_id},
        {"$set": {"status": ReservationStatus.CANCELLED}},
    )
    return {"message": "Reservation cancelled by admin"}


@router.post("/users/bulk-upload")
async def bulk_upload_users(
    file: UploadFile = File(...),
    default_password: str = Form("changeme123"),
    current_user: dict = Depends(require_admin),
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

        # Batch check existing emails to avoid N+1 queries
        all_emails = [str(row['email']).strip().lower() for _, row in df.iterrows()]
        existing_users = await db.users.find(
            {"email": {"$in": all_emails}}, {"_id": 0, "email": 1}
        ).to_list(len(all_emails))
        existing_emails = {u["email"] for u in existing_users}

        hashed_pw = hash_password(default_password)

        for idx, row in df.iterrows():
            try:
                email = str(row['email']).strip().lower()
                if email in existing_emails:
                    skipped += 1
                    continue

                user_doc = {
                    "id": str(uuid.uuid4()),
                    "email": email,
                    "password": hashed_pw,
                    "first_name": str(row['first_name']).strip(),
                    "last_name": str(row['last_name']).strip(),
                    "company": str(row.get('company', '')).strip() if pd.notna(row.get('company')) else None,
                    "role": UserRole.USER,
                    "assigned_buildings": [],
                    "main_building": None,
                    "tags": [],
                    "is_blocked": False,
                    "must_change_password": True,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
                await db.users.insert_one(user_doc)
                created += 1
            except (ValueError, KeyError, TypeError) as e:
                errors.append(f"Row {idx}: {str(e)}")

        return {
            "message": "Bulk upload complete",
            "created": created,
            "skipped": skipped,
            "errors": errors[:10],
        }
    except HTTPException:
        raise
    except (ValueError, pd.errors.ParserError, KeyError):
        raise HTTPException(status_code=400, detail="Failed to process upload file. Ensure it is a valid CSV or Excel file.")
