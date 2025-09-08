# backend/logs/routes.py
from fastapi import APIRouter, HTTPException, status, Depends, Query
from pymongo import DESCENDING, collection
from typing import List, Optional
from datetime import datetime, timedelta
from ..models import CartLogEntry, PurchaseLogEntry, Role
from ..database import get_cart_logs_collection, get_purchase_logs_collection
from .. import auth

router = APIRouter(
    prefix="/api/logs",
    tags=["Logs"]
)


@router.get('/cart', response_model=List[CartLogEntry])
async def get_cart_logs(
    current_user: auth.TokenData = Depends(auth.role_required([Role.ADMIN])),
    cart_logs_collection: collection.Collection = Depends(get_cart_logs_collection),
    user_identity: Optional[str] = Query(None, description="Filter by user identity"),
    action: Optional[str] = Query(None, description="Filter by action (add/remove)"),
    limit: int = Query(100, ge=1, le=1000, description="Number of logs to return"),
    hours: int = Query(24, ge=1, le=168, description="Hours to look back")
):
    """
    Retrieve cart operation logs. Admin only.
    """
    try:
        # Build filter query
        filter_query = {}
        
        # Time filter
        since = datetime.utcnow() - timedelta(hours=hours)
        filter_query["timestamp"] = {"$gte": since}
        
        # User filter
        if user_identity:
            filter_query["user_identity"] = user_identity
            
        # Action filter
        if action and action.lower() in ["add", "remove"]:
            filter_query["action"] = action.lower()
        
        # Query logs
        logs = list(cart_logs_collection.find(
            filter_query,
            {'_id': 0}
        ).sort("timestamp", DESCENDING).limit(limit))
        
        return logs
        
    except Exception as e:
        print(f"Error fetching cart logs: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch cart logs")


@router.get('/purchases', response_model=List[PurchaseLogEntry])
async def get_purchase_logs(
    current_user: auth.TokenData = Depends(auth.role_required([Role.ADMIN])),
    purchase_logs_collection: collection.Collection = Depends(get_purchase_logs_collection),
    user_identity: Optional[str] = Query(None, description="Filter by user identity"),
    payment_status: Optional[str] = Query(None, description="Filter by payment status"),
    limit: int = Query(100, ge=1, le=1000, description="Number of logs to return"),
    hours: int = Query(24, ge=1, le=168, description="Hours to look back")
):
    """
    Retrieve purchase logs. Admin only.
    """
    try:
        # Build filter query
        filter_query = {}
        
        # Time filter
        since = datetime.utcnow() - timedelta(hours=hours)
        filter_query["timestamp"] = {"$gte": since}
        
        # User filter
        if user_identity:
            filter_query["user_identity"] = user_identity
            
        # Payment status filter
        if payment_status and payment_status.upper() in ["PAID", "COMPLETED", "FAILED"]:
            filter_query["payment_status"] = payment_status.upper()
        
        # Query logs
        logs = list(purchase_logs_collection.find(
            filter_query,
            {'_id': 0}
        ).sort("timestamp", DESCENDING).limit(limit))
        
        return logs
        
    except Exception as e:
        print(f"Error fetching purchase logs: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch purchase logs")


@router.get('/summary')
async def get_logs_summary(
    current_user: auth.TokenData = Depends(auth.role_required([Role.ADMIN])),
    cart_logs_collection: collection.Collection = Depends(get_cart_logs_collection),
    purchase_logs_collection: collection.Collection = Depends(get_purchase_logs_collection),
    hours: int = Query(24, ge=1, le=168, description="Hours to look back")
):
    """
    Get a summary of cart and purchase activity. Admin only.
    """
    try:
        since = datetime.utcnow() - timedelta(hours=hours)
        
        # Cart activity summary
        cart_pipeline = [
            {"$match": {"timestamp": {"$gte": since}}},
            {"$group": {
                "_id": "$action",
                "count": {"$sum": 1},
                "total_quantity": {"$sum": "$quantity"}
            }}
        ]
        cart_summary = list(cart_logs_collection.aggregate(cart_pipeline))
        
        # Purchase activity summary
        purchase_pipeline = [
            {"$match": {"timestamp": {"$gte": since}}},
            {"$group": {
                "_id": "$payment_status",
                "count": {"$sum": 1},
                "total_amount": {"$sum": "$total_cost"}
            }}
        ]
        purchase_summary = list(purchase_logs_collection.aggregate(purchase_pipeline))
        
        # User activity summary
        user_activity_pipeline = [
            {"$match": {"timestamp": {"$gte": since}}},
            {"$group": {
                "_id": "$user_identity",
                "cart_operations": {"$sum": 1}
            }},
            {"$sort": {"cart_operations": -1}},
            {"$limit": 10}
        ]
        user_activity = list(cart_logs_collection.aggregate(user_activity_pipeline))
        
        return {
            "time_period_hours": hours,
            "cart_activity": cart_summary,
            "purchase_activity": purchase_summary,
            "top_users": user_activity,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        print(f"Error generating logs summary: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to generate logs summary")
