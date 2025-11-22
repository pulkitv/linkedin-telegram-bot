"""Telegram bot handlers and setup."""
from telegram import Update, constants
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes, ConversationHandler
)
import asyncio
from typing import Optional
import dateparser
from datetime import datetime
import pytz

from app.config import settings
from app.models import (
    get_session, Idea, Draft, Feedback, IdeaStatus, DraftStatus
)
from app.telemetry import get_logger
from app.scheduler import add_job_for_draft
from rag.pipeline import run_pipeline
from linkedin.client import publish_post, LinkedInPermissionsError
from .keyboards import (
    get_draft_keyboard, get_publish_keyboard, get_cancel_keyboard
)

logger = get_logger(__name__)

# Conversation states
WAITING_FOR_REVISION = 1
WAITING_FOR_SCHEDULE_TIME = 2

application: Optional[Application] = None


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    welcome_text = (
        "👋 Welcome to LinkedIn Post Generator!\n\n"
        "Send me any idea and I'll:\n"
        "• Research it thoroughly using web search\n"
        "• Find real examples and use cases\n"
        "• Analyze risks and criticisms\n"
        "• Generate a polished LinkedIn post\n\n"
        "Just type your idea to get started!"
    )
    await update.message.reply_text(welcome_text)


async def handle_idea(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle new idea messages."""
    if not update.message or not update.message.text:
        return
    
    chat_id = update.effective_chat.id
    idea_text = update.message.text
    
    # Send typing indicator
    await context.bot.send_chat_action(chat_id=chat_id, action=constants.ChatAction.TYPING)
    
    # Store idea in database
    with get_session() as session:
        idea = Idea(chat_id=chat_id, text=idea_text, status=IdeaStatus.PROCESSING)
        session.add(idea)
        session.commit()
        session.refresh(idea)
        idea_id = idea.id
    
    # Send working message
    working_msg = await update.message.reply_text("🔄 Working on your idea... This may take a few minutes.")
    
    try:
        # Run the RAG pipeline
        await run_pipeline(idea_id)
        
        # Get the generated draft
        with get_session() as session:
            draft = session.query(Draft).filter(
                Draft.idea_id == idea_id
            ).order_by(Draft.version.desc()).first()
            
            if draft:
                # Send draft with keyboard
                char_count = len(draft.text)
                draft_text = (
                    f"📝 *Draft v{draft.version}*\n\n"
                    f"```\n{draft.text}\n```\n\n"
                    f"~{char_count} chars"
                )
                
                await context.bot.edit_message_text(
                    text=draft_text,
                    chat_id=chat_id,
                    message_id=working_msg.message_id,
                    parse_mode='Markdown',
                    reply_markup=get_draft_keyboard(draft.id)
                )
                
                # Update idea status
                idea = session.get(Idea, idea_id)
                if idea:
                    idea.status = IdeaStatus.COMPLETED
                    session.add(idea)
                    session.commit()
            else:
                await context.bot.edit_message_text(
                    text="❌ Sorry, I couldn't generate a draft for your idea. Please try again.",
                    chat_id=chat_id,
                    message_id=working_msg.message_id
                )
                
    except Exception as e:
        logger.error("Pipeline failed", idea_id=idea_id, error=str(e))
        await context.bot.edit_message_text(
            text="❌ Something went wrong processing your idea. Please try again.",
            chat_id=chat_id,
            message_id=working_msg.message_id
        )
        
        # Update idea status
        with get_session() as session:
            idea = session.get(Idea, idea_id)
            if idea:
                idea.status = IdeaStatus.FAILED
                session.add(idea)
                session.commit()


async def handle_approve(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle approve button callback."""
    query = update.callback_query
    await query.answer()
    
    draft_id = int(query.data.split(":")[1])
    
    # Update draft status
    with get_session() as session:
        draft = session.get(Draft, draft_id)
        if draft:
            draft.status = DraftStatus.APPROVED
            session.add(draft)
            session.commit()
    
    # Show publish options
    await query.edit_message_reply_markup(
        reply_markup=get_publish_keyboard(draft_id)
    )
    
    await query.message.reply_text(
        "✅ Draft approved! Choose when to publish:",
        reply_markup=get_publish_keyboard(draft_id)
    )


async def handle_revise(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle revise button callback."""
    query = update.callback_query
    await query.answer()
    
    draft_id = int(query.data.split(":")[1])
    context.user_data['revising_draft_id'] = draft_id
    
    await query.message.reply_text(
        "✍️ Tell me what you'd like me to change about the post:",
        reply_markup=get_cancel_keyboard()
    )
    
    return WAITING_FOR_REVISION


async def handle_revision_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle revision feedback text."""
    if not update.message or not update.message.text:
        return WAITING_FOR_REVISION
    
    draft_id = context.user_data.get('revising_draft_id')
    if not draft_id:
        await update.message.reply_text("❌ Session expired. Please start over.")
        return ConversationHandler.END
    
    feedback_text = update.message.text
    chat_id = update.effective_chat.id
    
    # Send typing indicator
    await context.bot.send_chat_action(chat_id=chat_id, action=constants.ChatAction.TYPING)
    
    try:
        # Store feedback
        with get_session() as session:
            feedback = Feedback(draft_id=draft_id, text=feedback_text)
            session.add(feedback)
            session.commit()
        
        # Apply revision using PostEditor
        from rag.writers import apply_revision
        new_draft = await apply_revision(draft_id, feedback_text)
        
        if new_draft:
            char_count = len(new_draft.text)
            draft_text = (
                f"📝 *Draft v{new_draft.version}* (revised)\n\n"
                f"```\n{new_draft.text}\n```\n\n"
                f"~{char_count} chars"
            )
            
            await update.message.reply_text(
                text=draft_text,
                parse_mode='Markdown',
                reply_markup=get_draft_keyboard(new_draft.id)
            )
        else:
            await update.message.reply_text(
                "❌ Sorry, I couldn't apply your revision. Please try again."
            )
    
    except Exception as e:
        logger.error("Revision failed", draft_id=draft_id, error=str(e))
        await update.message.reply_text(
            "❌ Something went wrong with the revision. Please try again."
        )
    
    return ConversationHandler.END


async def handle_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle schedule button callback."""
    query = update.callback_query
    await query.answer()
    
    draft_id = int(query.data.split(":")[1])
    context.user_data['scheduling_draft_id'] = draft_id
    
    await query.message.reply_text(
        "🗓️ When should I post this? (e.g., 'tomorrow 9am', 'Monday 7:30 pm')",
        reply_markup=get_cancel_keyboard()
    )
    
    return WAITING_FOR_SCHEDULE_TIME


async def handle_schedule_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle schedule time input."""
    if not update.message or not update.message.text:
        return WAITING_FOR_SCHEDULE_TIME
    
    draft_id = context.user_data.get('scheduling_draft_id')
    if not draft_id:
        await update.message.reply_text("❌ Session expired. Please start over.")
        return ConversationHandler.END
    
    time_text = update.message.text
    
    try:
        # Parse the time
        tz = pytz.timezone(settings.default_timezone)
        parsed_time = dateparser.parse(
            time_text,
            settings={'TIMEZONE': settings.default_timezone, 'RETURN_AS_TIMEZONE_AWARE': True}
        )
        
        if not parsed_time:
            await update.message.reply_text(
                "❌ I couldn't understand that time. Please try again (e.g., 'tomorrow 9am', 'Monday 7:30 pm')"
            )
            return WAITING_FOR_SCHEDULE_TIME
        
        # Convert to UTC for storage
        utc_time = parsed_time.astimezone(pytz.UTC)
        
        # Check if time is in the future
        if utc_time <= datetime.now(pytz.UTC):
            await update.message.reply_text(
                "❌ Please choose a time in the future."
            )
            return WAITING_FOR_SCHEDULE_TIME
        
        # Schedule the job
        job_id = add_job_for_draft(draft_id, utc_time, settings.default_timezone)
        
        # Format time for confirmation
        local_time = utc_time.astimezone(tz)
        time_str = local_time.strftime("%A, %B %d at %I:%M %p %Z")
        
        await update.message.reply_text(
            f"✅ Post scheduled for {time_str}\n\n"
            f"I'll automatically publish it at that time. You can cancel anytime by contacting me."
        )
        
    except Exception as e:
        logger.error("Schedule parsing failed", draft_id=draft_id, error=str(e))
        await update.message.reply_text(
            "❌ Something went wrong scheduling your post. Please try again."
        )
    
    return ConversationHandler.END


async def handle_post_now(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle immediate posting."""
    query = update.callback_query
    await query.answer()
    
    draft_id = int(query.data.split(":")[1])
    
    try:
        with get_session() as session:
            draft = session.get(Draft, draft_id)
            if not draft:
                await query.message.reply_text("❌ Draft not found.")
                return
            
            # Try to publish to LinkedIn
            try:
                result = publish_post(draft.text)
                draft.status = DraftStatus.PUBLISHED
                session.add(draft)
                session.commit()
                
                await query.message.reply_text(
                    f"🎉 Successfully published to LinkedIn!\n\n"
                    f"Post ID: {result.get('id', 'N/A')}"
                )
                
            except LinkedInPermissionsError:
                # Fallback mode
                await query.message.reply_text(
                    f"📋 LinkedIn API not available. Here's your post to copy:\n\n"
                    f"```\n{draft.text}\n```\n\n"
                    f"Please copy this and post manually to LinkedIn."
                )
                
    except Exception as e:
        logger.error("Publishing failed", draft_id=draft_id, error=str(e))
        await query.message.reply_text("❌ Failed to publish. Please try again.")


async def handle_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle cancel operation."""
    query = update.callback_query
    await query.answer()
    
    await query.message.reply_text("❌ Operation cancelled.")
    context.user_data.clear()
    return ConversationHandler.END


async def setup_telegram_bot() -> Application:
    """Setup and configure the Telegram bot."""
    global application
    
    # Create application
    application = Application.builder().token(settings.telegram_bot_token).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    
    # Conversation handler for revisions and scheduling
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
    
    # Other callback handlers
    application.add_handler(CallbackQueryHandler(handle_approve, pattern="^approve:"))
    application.add_handler(CallbackQueryHandler(handle_post_now, pattern="^post_now:"))
    
    # Handle all text messages as ideas
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_idea))
    
    # Initialize the bot
    await application.initialize()
    
    # Setup webhook or polling
    if settings.telegram_use_polling:
        logger.info("Starting Telegram bot in polling mode")
        # Note: In production, you'd start polling in a separate task
    else:
        if settings.telegram_webhook_url:
            await application.bot.set_webhook(url=settings.telegram_webhook_url)
            logger.info("Telegram webhook configured", url=settings.telegram_webhook_url)
    
    return application


async def start_polling() -> None:
    """Start polling mode (for development)."""
    if application:
        await application.start()
        await application.updater.start_polling()
        logger.info("Telegram bot polling started")


async def stop_polling() -> None:
    """Stop polling mode."""
    if application:
        await application.updater.stop()
        await application.stop()