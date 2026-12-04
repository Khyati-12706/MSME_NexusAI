"""Business registration and profile management routes."""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.schemas.business import (
    BusinessProfileResponse,
    BusinessRegisterRequest,
    BusinessUpdateRequest,
)
from app.services.business_service import (
    get_business_profile,
    get_primary_business_for_user,
    register_business,
    update_business_profile,
)

router = APIRouter(prefix="/business", tags=["Business"])


@router.post(
    "/register",
    response_model=BusinessProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_business(
    payload: BusinessRegisterRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    """Create a business profile and capabilities for the signed-in user."""
    business = register_business(current_user, payload)
    return BusinessProfileResponse(
        business=business,
        message="Business registered successfully.",
    )


@router.get("/me", response_model=Optional[BusinessProfileResponse])
def read_my_business(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Optional[BusinessProfileResponse]:
    """Return the signed-in user's primary business profile, if registered."""
    business = get_primary_business_for_user(current_user)
    if business is None:
        return None
    return BusinessProfileResponse(
        business=business,
        message="Business profile retrieved successfully.",
    )


@router.get("/profile/{business_id}", response_model=BusinessProfileResponse)
def read_business_profile(
    business_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    """Retrieve a specific business profile by UUID."""
    business = get_business_profile(current_user, business_id)
    return BusinessProfileResponse(
        business=business,
        message="Business profile retrieved successfully.",
    )


@router.put("/profile/{business_id}", response_model=BusinessProfileResponse)
def edit_business_profile(
    business_id: UUID,
    payload: BusinessUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    """Update a specific business profile and its capabilities."""
    business = update_business_profile(current_user, business_id, payload)
    return BusinessProfileResponse(
        business=business,
        message="Business profile updated successfully.",
    )

