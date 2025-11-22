"""FastAPI main application."""
from fastapi import FastAPI, Request, HTTPException
from contextlib import asynccontextmanager
import asyncio
from typing import AsyncGenerator

from .config import settings
from .models import create_db_and_tables
from .scheduler import init_scheduler, shutdown_scheduler
from .telemetry import configure_logging, get_logger
from bot.telegram_bot import setup_telegram_bot, application

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan management."""
    # Startup
    configure_logging()
    logger.info("Starting application")
    
    # Create database tables
    create_db_and_tables()
    logger.info("Database tables created")
    
    # Initialize scheduler
    init_scheduler()
    
    # Setup Telegram bot
    await setup_telegram_bot()
    logger.info("Telegram bot configured")
    
    yield
    
    # Shutdown
    logger.info("Shutting down application")
    shutdown_scheduler()
    if application:
        await application.shutdown()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="LinkedIn Telegram Bot",
        description="RAG-based LinkedIn post generator via Telegram",
        version="0.1.0",
        lifespan=lifespan
    )
    
    @app.get("/healthz")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "service": "linkedin-telegram-bot"}
    
    @app.post("/telegram/webhook")
    async def telegram_webhook(request: Request):
        """Telegram webhook endpoint."""
        if not application:
            raise HTTPException(status_code=503, detail="Bot not initialized")
        
        try:
            data = await request.json()
            await application.process_update(data)
            return {"status": "ok"}
        except Exception as e:
            logger.error("Webhook processing failed", error=str(e))
            raise HTTPException(status_code=500, detail="Processing failed")
    
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)