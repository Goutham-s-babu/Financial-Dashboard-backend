from app.routers.auth import router as auth_router
from app.routers.users import router as users_router
from app.routers.records import router as records_router
from app.routers.categories import router as categories_router
from app.routers.dashboard import router as dashboard_router

__all__ = [
    "auth_router",
    "users_router",
    "records_router",
    "categories_router",
    "dashboard_router",
]
