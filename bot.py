from __future__ import annotations

import logging

from telegram import (
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from config import Settings, get_settings
from sheets_service import SheetsService, WorkObject


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

SELECT_OBJECT, WAIT_LOCATION = range(2)

USER_SELECTED_OBJECT_KEY = "selected_object_id"


def build_objects_keyboard(objects: list[WorkObject]) -> ReplyKeyboardMarkup:
    rows = [[obj.object_name] for obj in objects]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def build_location_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton("Send location", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    sheets: SheetsService = context.application.bot_data["sheets_service"]
    user = update.effective_user
    if user is None or update.message is None:
        return ConversationHandler.END

    if not sheets.is_employee_active(user.id):
        await update.message.reply_text(
            "You are not registered or inactive. Contact admin.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ConversationHandler.END

    objects = sheets.get_objects()
    if not objects:
        await update.message.reply_text(
            "No work objects configured. Ask admin to fill sheet 'objects'.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ConversationHandler.END

    context.user_data["objects_by_name"] = {obj.object_name: obj for obj in objects}

    await update.message.reply_text(
        "Choose your work object:",
        reply_markup=build_objects_keyboard(objects),
    )
    return SELECT_OBJECT


async def choose_object(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message is None:
        return ConversationHandler.END

    text = (update.message.text or "").strip()
    objects_by_name: dict[str, WorkObject] = context.user_data.get("objects_by_name", {})
    selected = objects_by_name.get(text)

    if selected is None:
        await update.message.reply_text("Choose object from keyboard.")
        return SELECT_OBJECT

    context.user_data[USER_SELECTED_OBJECT_KEY] = selected.object_id
    await update.message.reply_text(
        f"Object selected: {selected.object_name}. Now send your location.",
        reply_markup=build_location_keyboard(),
    )
    return WAIT_LOCATION


def get_selected_object(context: ContextTypes.DEFAULT_TYPE) -> WorkObject | None:
    object_id = context.user_data.get(USER_SELECTED_OBJECT_KEY)
    objects_by_name: dict[str, WorkObject] = context.user_data.get("objects_by_name", {})
    for obj in objects_by_name.values():
        if obj.object_id == object_id:
            return obj
    return None


async def receive_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    sheets: SheetsService = context.application.bot_data["sheets_service"]
    user = update.effective_user
    message = update.message
    if user is None or message is None or message.location is None:
        return ConversationHandler.END

    selected_object = get_selected_object(context)
    if selected_object is None:
        await message.reply_text(
            "Object is not selected. Send /start again.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ConversationHandler.END

    full_name = " ".join(
        [part for part in [user.first_name, user.last_name] if part]
    ).strip()

    distance_m, status = sheets.append_checkin(
        telegram_user_id=user.id,
        username=user.username or "",
        full_name=full_name,
        selected_object=selected_object,
        user_lat=message.location.latitude,
        user_lon=message.location.longitude,
    )

    if status == "OK":
        text = (
            f"Check-in accepted for {selected_object.object_name}.\n"
            f"Distance: {distance_m:.1f} m."
        )
    else:
        text = (
            f"Check-in saved, but you are outside allowed radius for "
            f"{selected_object.object_name}.\nDistance: {distance_m:.1f} m "
            f"(allowed {selected_object.radius_m} m)."
        )

    await message.reply_text(text, reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message:
        await update.message.reply_text("Cancelled.", reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END


async def fallback_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text("Use /start to begin check-in.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Unhandled exception", exc_info=context.error)


def build_application(settings: Settings) -> Application:
    sheets = SheetsService(
        spreadsheet_id=settings.spreadsheet_id,
        service_account_json=settings.google_service_account_json,
        service_account_info=settings.google_service_account_info,
        timezone=settings.timezone,
        default_radius_meters=settings.default_radius_meters,
    )
    app = Application.builder().token(settings.bot_token).build()
    app.bot_data["sheets_service"] = sheets

    conversation = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            SELECT_OBJECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, choose_object)
            ],
            WAIT_LOCATION: [MessageHandler(filters.LOCATION, receive_location)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(conversation)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, fallback_text))
    app.add_error_handler(error_handler)
    return app


def main() -> None:
    settings = get_settings()
    app = build_application(settings)
    if settings.bot_mode == "webhook":
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            webhook_url=settings.webhook_url,
            allowed_updates=Update.ALL_TYPES,
        )
        return

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
