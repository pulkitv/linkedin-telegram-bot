"""Telegram inline keyboards for bot interactions."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def get_draft_keyboard(draft_id: int) -> InlineKeyboardMarkup:
    """Get inline keyboard for draft approval/revision/scheduling."""
    keyboard = [
        [
            InlineKeyboardButton("👍 Approve", callback_data=f"approve:{draft_id}"),
            InlineKeyboardButton("✍️ Revise", callback_data=f"revise:{draft_id}"),
            InlineKeyboardButton("🗓️ Schedule", callback_data=f"schedule:{draft_id}")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_publish_keyboard(draft_id: int) -> InlineKeyboardMarkup:
    """Get inline keyboard for immediate publishing or scheduling."""
    keyboard = [
        [
            InlineKeyboardButton("📤 Post Now", callback_data=f"post_now:{draft_id}"),
            InlineKeyboardButton("🗓️ Pick Time", callback_data=f"pick_time:{draft_id}")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard to cancel current operation."""
    keyboard = [
        [InlineKeyboardButton("❌ Cancel", callback_data="cancel")]
    ]
    return InlineKeyboardMarkup(keyboard)