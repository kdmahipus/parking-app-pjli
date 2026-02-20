import os
import logging
from typing import Optional
from fastapi import APIRouter, Depends

from database import db
from auth.security import require_admin
from models import UserRole, ReservationStatus

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/reports/stats")
async def get_stats(
    building_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(require_admin),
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
                "confirmed": 0,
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
            "occupancy_rate": round((confirmed / total_slots * 100) if total_slots > 0 else 0, 2),
        },
        "daily_breakdown": list(daily_stats.values()),
        "building_breakdown": list(building_stats.values()),
    }


@router.get("/reports/ai-insights")
async def get_ai_insights(
    building_id: Optional[str] = None,
    current_user: dict = Depends(require_admin),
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
            system_message="You are a parking analytics expert. Analyze the data and provide 3-5 actionable insights about parking usage patterns, recommendations for optimization, and predictions. Be concise and business-focused.",
        ).with_model("openai", "gpt-4o")

        user_message = UserMessage(text=f"Analyze this parking data and provide insights:\n{data_summary}")
        response = await chat.send_message(user_message)

        return {"insights": response}
    except Exception as e:
        logger.error(f"AI insights error: {e}")
        return {"insights": f"Unable to generate AI insights: {str(e)}"}
