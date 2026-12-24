from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import Base, engine, SessionLocal
from app.models.models import AdminUser, MenuItem, ServiceQueue, TokenRecord
from app.routers import (
    admin_router,
    cafe_router,
    dean_router,
    printing_router,
    queues_router,
    tokens_router,
)
from app.utils.auth import sync_staff


def init_database():
    """
    Creates tables and seeds initial realistic demo data if fresh.
    """
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # Check if queues exist
        if db.query(ServiceQueue).count() == 0:
            db.add_all([
                ServiceQueue(
                    id="dean",
                    name="Dean Office",
                    prefix="D",
                    avg_duration_minutes=3,
                    service_hours_str="9:00 AM – 1:00 PM & 3:00 PM – 5:00 PM",
                    is_open=True,
                ),
                ServiceQueue(
                    id="printing",
                    name="Printing Shop",
                    prefix="P",
                    avg_duration_minutes=4,
                    service_hours_str="8:30 AM – 8:00 PM",
                    is_open=True,
                ),
                ServiceQueue(
                    id="cafe",
                    name="Campus Café",
                    prefix="C",
                    avg_duration_minutes=5,
                    service_hours_str="8:00 AM – 9:00 PM",
                    is_open=True,
                ),
            ])
            db.commit()

        sync_staff(db)

        # Seed café menu
        if db.query(MenuItem).count() == 0:
            db.add_all([
                MenuItem(name="Cold Coffee", price=25, prep_time_minutes=3),
                MenuItem(name="Cold Coffee + Ice Cream", price=40, prep_time_minutes=4),
                MenuItem(name="KitKat Shake", price=40, prep_time_minutes=5),
                MenuItem(name="Oreo Shake", price=40, prep_time_minutes=5),
                MenuItem(name="Veg Patties", price=15, prep_time_minutes=2),
                MenuItem(name="Paneer Patties", price=20, prep_time_minutes=2),
                MenuItem(name="Cheese Patties", price=25, prep_time_minutes=3),
                MenuItem(name="Sandwich", price=30, prep_time_minutes=5),
                MenuItem(name="Cheese Sandwich", price=40, prep_time_minutes=5),
                MenuItem(name="Grilled Sandwich", price=45, prep_time_minutes=6),
            ])
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS for frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount All API Routers
app.include_router(queues_router, prefix=settings.API_V1_PREFIX)
app.include_router(dean_router, prefix=settings.API_V1_PREFIX)
app.include_router(printing_router, prefix=settings.API_V1_PREFIX)
app.include_router(cafe_router, prefix=settings.API_V1_PREFIX)
app.include_router(tokens_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "healthy",
        "docs": "/docs",
        "endpoints": {
            "queue_status": f"{settings.API_V1_PREFIX}/queues/status",
            "dean": f"{settings.API_V1_PREFIX}/dean",
            "printing": f"{settings.API_V1_PREFIX}/printing",
            "cafe": f"{settings.API_V1_PREFIX}/cafe",
            "tokens": f"{settings.API_V1_PREFIX}/tokens",
            "admin": f"{settings.API_V1_PREFIX}/admin",
        },
    }


@app.get("/health")
def health_check():
    return {"status": "ok"}
