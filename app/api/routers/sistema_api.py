from fastapi import APIRouter

from app.api.responses import ApiResponse


router = APIRouter(tags=["Sistema"])


@router.get("/")
def read_root() -> ApiResponse[None]:
    return ApiResponse[None](
        success=True,
        message="API is running successfully",
        data=None,
    )

