#!/usr/bin/env python3
"""Direct bot runner without complex async handling."""
import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if __name__ == "__main__":
    from app.config import settings
    from app.models import create_db_and_tables
    from app.telemetry import configure_logging, get_logger
    from telegram.ext import Application
    from bot.telegram_bot import start_command, handle_idea, handle_approve, handle_revise, handle_schedule, handle_post_now, handle_cancel, handle_revision_text, handle_schedule_time, WAITING_FOR_REVISION, WAITING_FOR_SCHEDULE_TIME
    from telegram.ext import CommandHandler, MessageHandler, CallbackQueryHandler, filters, ConversationHandler
    
    # Configure logging
    configure_logging()
    logger = get_logger(__name__)
    
    logger.info("🚀 Starting LinkedIn Telegram Bot...")
    logger.info(f"Bot token: {settings.telegram_bot_token[:10]}...")
    
    # Create database
    create_db_and_tables()
    logger.info("📁 Database initialized")
    
    # Create application
    application = Application.builder().token(settings.telegram_bot_token).build()
    
    # Add handlers manually
    application.add_handler(CommandHandler("start", start_command))
    
    # Conversation handler
    conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(handle_revise, pattern="^revise:"),
            CallbackQueryHandler(handle_schedule, pattern="^schedule:")
        ],
        states={
            WAITING_FOR_REVISION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_revision_text)
            ],
            WAITING_FOR_SCHEDULE_TIME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_schedule_time)
            ]
        },
        fallbacks=[CallbackQueryHandler(handle_cancel, pattern="^cancel$")]
    )
    
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(handle_approve, pattern="^approve:"))
    application.add_handler(CallbackQueryHandler(handle_post_now, pattern="^post_now:"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_idea))
    
    logger.info("🤖 Bot is running! Send /start to your bot to begin.")
    logger.info("Press Ctrl+C to stop the bot")
    
    # Start polling
    application.run_polling(drop_pending_updates=True)