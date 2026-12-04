"""Business registration, profile management, and completion scoring service."""

from typing import Any, Optional
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.supabase_client import get_supabase_user_client
from app.schemas.business import (
    BusinessCapabilitiesOut,
    BusinessProfileData,
    BusinessRegisterRequest,
    BusinessUpdateRequest,
)

logger = get_logger(__name__)


def calculate_profile_completion(
    business_row: dict[str, Any],
    capabilities_row: Optional[dict[str, Any]] = None,
) -> tuple[int, list[str]]:
    """Compute profile completion percentage and list any missing fields."""
    caps = capabilities_row or {}

    checks: list[tuple[str, bool]] = [
        ("Business Name", bool(business_row.get("business_name"))),
        ("Owner Name", bool(business_row.get("owner_name"))),
        ("Contact Email", bool(business_row.get("email"))),
        ("Phone Number", bool(business_row.get("phone"))),
        ("Registration Type", bool(business_row.get("registration_type"))),
        ("Udyam Number", bool(business_row.get("udyam_number"))),
        ("Industry", bool(business_row.get("industry"))),
        ("Business Category", bool(business_row.get("category"))),
        ("Business Size", bool(business_row.get("business_size"))),
        ("Location", bool(business_row.get("location"))),
        ("State & District", bool(business_row.get("state") and business_row.get("district"))),
        ("Business Description", bool(business_row.get("description"))),
        ("Products Manufactured", bool(caps.get("products"))),
        ("Services Offered", bool(caps.get("services"))),
        ("Production Capacity", bool(caps.get("production_capacity"))),
        ("Machinery / Resources", bool(caps.get("machinery"))),
        ("Raw Materials Required", bool(caps.get("raw_materials"))),
    ]

    completed = sum(1 for _label, ok in checks if ok)
    missing = [label for label, ok in checks if not ok]
    percentage = round((completed / len(checks)) * 100)
    return percentage, missing


def _assemble_business_profile(
    business_row: dict[str, Any],
    capabilities_row: Optional[dict[str, Any]],
) -> BusinessProfileData:
    """Map Supabase database rows to BusinessProfileData schema."""
    percentage, missing = calculate_profile_completion(business_row, capabilities_row)
    caps_data = capabilities_row or {}

    capabilities = BusinessCapabilitiesOut(
        id=UUID(caps_data["id"]) if caps_data.get("id") else None,
        business_id=UUID(caps_data["business_id"]) if caps_data.get("business_id") else None,
        products=list(caps_data.get("products") or []),
        services=list(caps_data.get("services") or []),
        production_capacity=str(caps_data.get("production_capacity") or ""),
        machinery=list(caps_data.get("machinery") or []),
        raw_materials=list(caps_data.get("raw_materials") or []),
        created_at=caps_data.get("created_at"),
    )

    return BusinessProfileData(
        id=UUID(business_row["id"]),
        owner_id=UUID(business_row["owner_id"]),
        business_name=business_row["business_name"],
        owner_name=business_row.get("owner_name", ""),
        email=business_row.get("email", ""),
        phone=business_row.get("phone", ""),
        registration_type=business_row["registration_type"],
        udyam_number=business_row.get("udyam_number"),
        industry=business_row["industry"],
        category=business_row["category"],
        business_size=business_row["business_size"],
        location=business_row["location"],
        state=business_row["state"],
        district=business_row["district"],
        description=business_row.get("description", ""),
        capabilities=capabilities,
        completion_percentage=percentage,
        missing_fields=missing,
        created_at=business_row.get("created_at"),
        updated_at=business_row.get("updated_at"),
    )


def register_business(
    current_user: AuthenticatedUser,
    payload: BusinessRegisterRequest,
) -> BusinessProfileData:
    """Create a business profile and its capabilities for the authenticated user."""
    client = get_supabase_user_client(current_user.access_token)

    business_insert = {
        "owner_id": str(current_user.id),
        "business_name": payload.business_name.strip(),
        "owner_name": payload.owner_name.strip(),
        "email": str(payload.email),
        "phone": payload.phone.strip(),
        "registration_type": payload.registration_type.strip(),
        "udyam_number": payload.udyam_number.strip() if payload.udyam_number else None,
        "industry": payload.industry.strip(),
        "category": payload.category.strip(),
        "business_size": payload.business_size.strip(),
        "location": payload.location.strip(),
        "state": payload.state.strip(),
        "district": payload.district.strip(),
        "description": payload.description.strip(),
    }

    try:
        # Ensure public.users row exists before inserting FK owner_id
        client.table("users").upsert(
            {
                "id": str(current_user.id),
                "email": current_user.email,
                "full_name": current_user.full_name or payload.owner_name.strip(),
            },
            on_conflict="id",
        ).execute()

        biz_res = client.table("businesses").insert(business_insert).execute()
        if not biz_res.data:
            raise AppException(
                message="Failed to create business profile.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="BUSINESS_CREATE_FAILED",
            )
        business_row = biz_res.data[0]
        business_id = business_row["id"]

        caps_insert = {
            "business_id": business_id,
            "products": [item.strip() for item in payload.capabilities.products if item.strip()],
            "services": [item.strip() for item in payload.capabilities.services if item.strip()],
            "production_capacity": payload.capabilities.production_capacity.strip(),
            "machinery": [item.strip() for item in payload.capabilities.machinery if item.strip()],
            "raw_materials": [
                item.strip() for item in payload.capabilities.raw_materials if item.strip()
            ],
        }
        caps_res = client.table("business_capabilities").insert(caps_insert).execute()
        capabilities_row = caps_res.data[0] if caps_res.data else None

        # Create an initial platform welcome notification
        try:
            client.table("notifications").insert(
                {
                    "business_id": business_id,
                    "title": "Business Profile Registered",
                    "message": (
                        f"{business_row['business_name']} is now registered on MSME Nexus AI. "
                        "You can manage your profile or interact with the AI Assistant."
                    ),
                    "notification_type": "success",
                    "source_module": "platform",
                }
            ).execute()
        except APIError as notify_exc:
            logger.warning("Could not create welcome notification: %s", notify_exc.message)

        return _assemble_business_profile(business_row, capabilities_row)
    except APIError as exc:
        raise AppException(
            message=f"Database error while registering business: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def get_business_profile(
    current_user: AuthenticatedUser,
    business_id: UUID,
) -> BusinessProfileData:
    """Fetch a business profile by ID (enforced by Supabase RLS)."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        biz_res = (
            client.table("businesses")
            .select("*")
            .eq("id", str(business_id))
            .limit(1)
            .execute()
        )
        if not biz_res.data:
            raise AppException(
                message="Business profile not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="BUSINESS_NOT_FOUND",
            )
        business_row = biz_res.data[0]

        caps_res = (
            client.table("business_capabilities")
            .select("*")
            .eq("business_id", str(business_id))
            .limit(1)
            .execute()
        )
        capabilities_row = caps_res.data[0] if caps_res.data else None
        return _assemble_business_profile(business_row, capabilities_row)
    except APIError as exc:
        raise AppException(
            message=f"Database error while retrieving business: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def get_primary_business_for_user(
    current_user: AuthenticatedUser,
) -> Optional[BusinessProfileData]:
    """Return the authenticated user's most recently created business, or None."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        biz_res = (
            client.table("businesses")
            .select("*")
            .eq("owner_id", str(current_user.id))
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        if not biz_res.data:
            return None

        business_row = biz_res.data[0]
        caps_res = (
            client.table("business_capabilities")
            .select("*")
            .eq("business_id", business_row["id"])
            .limit(1)
            .execute()
        )
        capabilities_row = caps_res.data[0] if caps_res.data else None
        return _assemble_business_profile(business_row, capabilities_row)
    except APIError as exc:
        raise AppException(
            message=f"Database error while fetching user business: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def update_business_profile(
    current_user: AuthenticatedUser,
    business_id: UUID,
    payload: BusinessUpdateRequest,
) -> BusinessProfileData:
    """Update a business profile and/or its capabilities."""
    client = get_supabase_user_client(current_user.access_token)

    # Verify existence & RLS ownership first
    existing = get_business_profile(current_user, business_id)

    update_fields: dict[str, Any] = {}
    for field_name in (
        "business_name",
        "owner_name",
        "email",
        "phone",
        "registration_type",
        "udyam_number",
        "industry",
        "category",
        "business_size",
        "location",
        "state",
        "district",
        "description",
    ):
        value = getattr(payload, field_name)
        if value is not None:
            update_fields[field_name] = (
                str(value).strip() if isinstance(value, str) else str(value)
            )

    try:
        if update_fields:
            client.table("businesses").update(update_fields).eq(
                "id", str(business_id)
            ).execute()

        if payload.capabilities is not None:
            caps_upsert = {
                "business_id": str(business_id),
                "products": [
                    item.strip()
                    for item in payload.capabilities.products
                    if item.strip()
                ],
                "services": [
                    item.strip()
                    for item in payload.capabilities.services
                    if item.strip()
                ],
                "production_capacity": payload.capabilities.production_capacity.strip(),
                "machinery": [
                    item.strip()
                    for item in payload.capabilities.machinery
                    if item.strip()
                ],
                "raw_materials": [
                    item.strip()
                    for item in payload.capabilities.raw_materials
                    if item.strip()
                ],
            }
            client.table("business_capabilities").upsert(
                caps_upsert, on_conflict="business_id"
            ).execute()

        return get_business_profile(current_user, existing.id)
    except APIError as exc:
        raise AppException(
            message=f"Database error while updating business: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc

