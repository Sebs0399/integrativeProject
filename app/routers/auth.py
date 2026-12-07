from fastapi import APIRouter, HTTPException, status

from app.config import settings
from app.security import LoginRequest, TokenResponse, authenticate_client, create_access_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Generate Bearer access token",
)
def generate_token(payload: LoginRequest) -> TokenResponse:
    """Authenticate credentials and issue a single-role Bearer JWT."""
    if not authenticate_client(payload.username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(subject=payload.username, role=settings.api_role)
    return TokenResponse(
        access_token=token,
        role=settings.api_role,
        expires_in=settings.jwt_expire_minutes * 60,
    )

