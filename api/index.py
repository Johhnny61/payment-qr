import hashlib
import html
import io
import json
import logging
import os
import re
import traceback
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import parse_qs, quote, unquote, unquote_plus, urlparse

import qrcode
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    Update,
)
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from PIL import Image, ImageDraw
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

# Настройка логирования для Vercel Runtime Logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("elqr_bot")

ROOT_DIR = Path(__file__).resolve().parent.parent
LOGO_PATH = ROOT_DIR / "logo.png"
STATE_PATH = Path("/tmp/state.json")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
BASE_ELQR = os.getenv("BASE_ELQR", "").strip()
PUBLIC_URL = os.getenv("PUBLIC_URL", "").strip().rstrip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "elqr_secret_token").strip()

UNIVERSAL_QR_PREFIX = "https://pay.payqr.kg/#{payload}"

# Удалять ли тег 59 (ФИО / имя получателя)
STRIP_MERCHANT_NAME = os.getenv("STRIP_MERCHANT_NAME", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)

ALLOWED_USERS_RAW = os.getenv("ALLOWED_USERS", "").strip()
ALLOWED_USERS = (
    {int(uid.strip()) for uid in ALLOWED_USERS_RAW.split(",") if uid.strip().isdigit()}
    if ALLOWED_USERS_RAW
    else set()
)

BANKS_CONFIG = {
    "BANK_MBANK": (
        "mbank",
        "MBANK",
        "elqr-mbank://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/mbank/id922922121",
        "https://play.google.com/store/apps/details?id=com.maanavan.mb_kyrgyzstan",
    ),
    "BANK_OPTIMA": (
        "optima",
        "Optima24",
        "elqr-optima://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/optima24/id1021852052",
        "https://play.google.com/store/apps/details?id=kz.optimabank.optima24",
    ),
    "BANK_OBANK": (
        "obank",
        "O!Bank",
        "elqr-obank://payqr.kg/#{payload}",
        "https://apps.apple.com/ru/app/мой-о-банк/id1257075492",
        "https://play.google.com/store/apps/details?id=kg.o.nurtelecom",
    ),
    "BANK_BAKAI": (
        "bakai",
        "Bakai Bank",
        "https://bakai.app/#{payload}",
        "https://apps.apple.com/kg/app/bakai/id1484066942",
        "https://play.google.com/store/apps/details?id=kg.bakai.mobile",
    ),
    "BANK_DEMIR": (
        "demir",
        "DemirBank",
        "elqr-demirbank://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/demirbank-bank-for-your-life/id884950934",
        "https://play.google.com/store/apps/details?id=kg.demirbank.mobileib.v3",
    ),
    "BANK_KICB": (
        "kicb",
        "KICB",
        "kicb-elqr://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/kicb/id1600444808",
        "https://play.google.com/store/apps/details?id=net.kicb.ibankprod",
    ),
    "BANK_COMPANION": (
        "companion",
        "Компаньон",
        "elqr-kompanion://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/kompanion/id1459828752",
        "https://play.google.com/store/apps/details?id=com.kp.kompanion",
    ),
    "BANK_SIMBANK": (
        "simbank",
        "Simbank",
        "elqr-simbank://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/simbank-мобильный-банк-онлайн/id6499126462",
        "https://play.google.com/store/apps/details?id=com.doscredo.simbank",
    ),
    "BANK_ABANK": (
        "abank",
        "ABank (Айыл)",
        "abank-elqr://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/abank/id6738693679",
        "https://play.google.com/store/apps/details?id=com.aiylbank.abank",
    ),
    "BANK_ELKART": (
        "elkart",
        "Элкарт Мобайл",
        "elqr-mobile://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/элкарт-мобайл/id1310526303",
        "https://play.google.com/store/apps/details?id=com.ipc_app",
    ),
    "BANK_BTB": (
        "btb",
        "BTB",
        "elqr-btb://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/btb/id6479300402",
        "https://play.google.com/store/apps/details?id=kg.baitushum.mobile",
    ),
    "BANK_FINIK": (
        "finik",
        "Finik",
        "elqr-finik://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/finik/id6499513142",
        "https://play.google.com/store/apps/details?id=kg.finik.app",
    ),
    "BANK_BEREKE": (
        "bereke",
        "Береке",
        "elqr-bereke.ab.kg://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/береке-2-0/id6478511446",
        "https://play.google.com/store/apps/details?id=kg.ab.abpay",
    ),
    "BANK_CAPITAL": (
        "capital",
        "Capital Online",
        "mb.capital.bank://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/capital-online/id1473113665",
        "https://play.google.com/store/apps/details?id=com.capitalbank.mobilebank",
    ),
    "BANK_ESB": (
        "esb",
        "ESB",
        "elqr-esb://payqr.kg/#{payload}",
        "",
        "https://play.google.com/store/apps/details?id=bs.esb.kg",
    ),
    "BANK_BEELINE": (
        "beeline",
        "Kolumda Beeline",
        "elqr-balance://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/kolumda-beeline/id842425573",
        "https://play.google.com/store/apps/details?id=kg.beeline.odp",
    ),
    "BANK_MBUSINESS": (
        "mbusiness",
        "MBusiness",
        "elqr-mbusiness://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/mbusiness/id1669393858",
        "https://play.google.com/store/apps/details?id=kg.cbk.mbusiness",
    ),
    "BANK_OBUSINESS": (
        "obusiness",
        "O!Business",
        "elqr-obusiness://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/yourbi/id6466800716",
        "https://play.google.com/store/apps/details?id=kg.yourbi",
    ),
    "BANK_OPTIMA_BIZ": (
        "optimabiz",
        "OptimaBusiness",
        "elqr-optimabusiness://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/optima-business/id6466985082",
        "https://play.google.com/store/apps/details?id=kg.optima.business.android",
    ),
    "BANK_BTB_BIZ": (
        "btbbiz",
        "BTB Business",
        "elqr-btb-business://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/btb-business/id6743792652",
        "https://play.google.com/store/apps/details?id=com.baitushum.btbbusiness",
    ),
    "BANK_XPAY_BIZ": (
        "xpaybiz",
        "xPay Business",
        "elqr-xpaybusiness://payqr.kg/#{payload}",
        "https://apps.apple.com/kg/app/xpay-business/id6737881426",
        "https://play.google.com/store/apps/details?id=com.telemedia.xpaybusiness",
    ),
}

BANKS_BY_SLUG = {data[0]: data for data in BANKS_CONFIG.values()}


# --- ХРАНЕНИЕ ВРЕМЕННОГО НОМЕРА ТЕЛЕФОНА ---

def load_custom_number() -> Optional[str]:
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            return data.get("phone")
        except Exception as e:
            logger.error(f"Ошибка чтения {STATE_PATH}: {e}")
    return None


def save_custom_number(phone: Optional[str]) -> None:
    try:
        STATE_PATH.write_text(json.dumps({"phone": phone}, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        logger.error(f"Ошибка записи {STATE_PATH}: {e}")


# --- ЛОГИКА TLV И КОНТРОЛЬНОГО ХВОСТА (SHA-256) ---

def get_enabled_banks():
    enabled = []
    for env_key, bank_data in BANKS_CONFIG.items():
        val = os.getenv(env_key, "false").strip().lower()
        if val in ("1", "true", "yes", "on"):
            enabled.append(bank_data)
    return enabled


def calc_qr_suffix(payload_with_6304: str) -> str:
    """
    Алгоритм из разбора с Mega:
    1. unquote_plus по строке (включая маркер 6304)
    2. отбрасываем маркер '6304' в конце ([:-4])
    3. кодируем в UTF-8 байты
    4. берём последние 4 hex-символа SHA-256 в нижнем регистре
    """
    decoded = unquote_plus(payload_with_6304)
    without_6304 = decoded[:-4] if decoded.endswith("6304") else decoded
    digest = hashlib.sha256(without_6304.encode("utf-8")).hexdigest().lower()
    return digest[-4:]


def extract_raw_payload(base_link_or_payload: str) -> str:
    raw = base_link_or_payload.strip().strip('"').strip("'")
    if "qr=" in raw:
        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        if "qr" in qs and qs["qr"]:
            raw = qs["qr"][0]
    if "#" in raw:
        raw = raw.split("#", 1)[1]
    raw = raw.strip()
    raw = re.sub(r"^https?://(?=000201)", "", raw)
    return raw


def parse_tlv_block(tlv_str: str) -> Dict[str, str]:
    tags: Dict[str, str] = {}
    i = 0
    while i < len(tlv_str):
        tag = tlv_str[i : i + 2]
        length = int(tlv_str[i + 2 : i + 4])
        if i + 4 + length <= len(tlv_str) and (
            i + 4 + length == len(tlv_str)
            or re.match(r"^\d{2}\d{2}", tlv_str[i + 4 + length :])
        ):
            tags[tag] = tlv_str[i + 4 : i + 4 + length]
            i += 4 + length
            continue

        # Поддержка URL-encoded значений, длина которых задана по декодированному тексту (например тег 34 / 59)
        j = i + 4 + length
        while j <= len(tlv_str):
            raw_val = tlv_str[i + 4 : j]
            if len(unquote_plus(raw_val)) == length:
                if j == len(tlv_str) or re.match(r"^\d{2}\d{2}", tlv_str[j:]):
                    tags[tag] = raw_val
                    i = j
                    break
            j += 1
        else:
            value = tlv_str[i + 4 : i + 4 + length]
            tags[tag] = value
            i += 4 + length
    return tags


def build_tlv_block(tags: Dict[str, str], keys_order=None) -> str:
    keys = keys_order if keys_order is not None else list(tags.keys())
    parts = []
    for tag in keys:
        val = tags[tag]
        decoded_len = len(unquote_plus(val))
        parts.append(f"{tag}{decoded_len:02d}{val}")
    return "".join(parts)


def get_current_phone_from_base() -> str:
    custom = load_custom_number()
    if custom:
        return custom
    try:
        raw = unquote(extract_raw_payload(BASE_ELQR))
        clean = re.sub(r"6304[0-9A-Za-z]{4}$", "", raw)
        top_tags = parse_tlv_block(clean)
        for tag_id, val in top_tags.items():
            if tag_id.isdigit() and 26 <= int(tag_id) <= 51:
                try:
                    sub_tags = parse_tlv_block(val)
                    if "10" in sub_tags and sub_tags["10"]:
                        return sub_tags["10"]
                except Exception:
                    continue
    except Exception as e:
        logger.warning(f"Не удалось извлечь телефон из BASE_ELQR: {e}")
    return "не определен"


def generate_elqr_payload(
    base_elqr: str,
    amount_som: float,
    phone_override: Optional[str] = None,
    force_no_amount: bool = False,
) -> str:
    raw = extract_raw_payload(base_elqr)
    clean_payload = re.sub(r"6304[0-9A-Za-z]{4}$", "", raw)
    tags = parse_tlv_block(clean_payload)

    if STRIP_MERCHANT_NAME:
        tags.pop("59", None)

    if phone_override:
        for tag_id, val in list(tags.items()):
            if tag_id.isdigit() and 26 <= int(tag_id) <= 51:
                try:
                    sub_tags = parse_tlv_block(val)
                    if "10" in sub_tags and len(sub_tags["10"]) == 12:
                        sub_tags["10"] = phone_override
                        tags[tag_id] = build_tlv_block(sub_tags)
                        break
                except Exception:
                    continue

    if amount_som > 0 and not force_no_amount:
        tags["54"] = str(round(amount_som * 100))
        tags["01"] = "12"
    else:
        tags.pop("54", None)
        tags["01"] = "11"

    ordered_keys = list(tags.keys())
    if "54" in ordered_keys and "53" in ordered_keys:
        ordered_keys.remove("54")
        idx_53 = ordered_keys.index("53")
        ordered_keys.insert(idx_53 + 1, "54")

    body = build_tlv_block(tags, ordered_keys)
    body_with_6304 = body + "6304"
    return body_with_6304 + calc_qr_suffix(body_with_6304)


# --- ГЕНЕРАЦИЯ ЭСТЕТИЧНОГО QR-КОДА С БЕЙДЖЕМ ---

def make_qr_image(data: str) -> bytes:
    """Генерирует QR-код с универсальной ссылкой pay.payqr.kg и логотипом в бейдже."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=16,
        border=3,
    )
    qr.add_data(data)
    qr.make(fit=True)

    qr_img = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=RoundedModuleDrawer(),
    ).convert("RGBA")

    if LOGO_PATH.exists():
        try:
            logo = Image.open(LOGO_PATH).convert("RGBA")

            bbox = logo.getbbox()
            if bbox:
                logo = logo.crop(bbox)

            qr_w, qr_h = qr_img.size

            max_logo_size = int(qr_w * 0.22)
            logo.thumbnail((max_logo_size, max_logo_size), Image.Resampling.LANCZOS)
            logo_w, logo_h = logo.size

            padding = int(max_logo_size * 0.14)
            badge_w = logo_w + padding * 2
            badge_h = logo_h + padding * 2
            corner_radius = int(min(badge_w, badge_h) * 0.24)

            badge = Image.new("RGBA", (badge_w, badge_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(badge)
            draw.rounded_rectangle(
                [(0, 0), (badge_w - 1, badge_h - 1)],
                radius=corner_radius,
                fill=(255, 255, 255, 255),
                outline=(226, 232, 240, 255),
                width=max(2, qr_w // 250),
            )

            badge.alpha_composite(logo, (padding, padding))

            badge_x = (qr_w - badge_w) // 2
            badge_y = (qr_h - badge_h) // 2
            qr_img.alpha_composite(badge, (badge_x, badge_y))

        except Exception as e:
            logger.error(f"Ошибка при наложении logo.png: {e}")

    final_img = qr_img.convert("RGB")
    buf = io.BytesIO()
    final_img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# --- TELEGRAM ROUTER ---

router = Router()


def is_allowed(message: Message) -> bool:
    user_id = message.from_user.id if message.from_user else None
    if not ALLOWED_USERS:
        return True
    allowed = user_id in ALLOWED_USERS
    if not allowed:
        logger.warning(f"Доступ запрещен для user_id={user_id}. Разрешенные: {ALLOWED_USERS}")
    return allowed


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    logger.info(f"Команда /start от user_id={message.from_user.id if message.from_user else None}")
    if not is_allowed(message):
        return

    enabled = get_enabled_banks()
    bank_names = ", ".join(b[1] for b in enabled) if enabled else "не выбраны"
    current_phone = get_current_phone_from_base()
    logo_status = "установлен ✅" if LOGO_PATH.exists() else "не найден в репозитории"

    await message.answer(
        "<b>Генератор ELQR-ссылок и QR-кодов</b>\n\n"
        "• Отправьте сумму в сомах (например: <code>1500</code> или <code>250.50</code>).\n"
        "• Отправьте <code>0</code> для QR со свободной суммой.\n"
        "• Сменить номер получателя: <code>/number 996555555555</code>\n\n"
        f"📱 <b>Текущий номер:</b> <code>{current_phone}</code>\n"
        f"🖼 <b>Логотип:</b> {logo_status}\n"
        f"🏦 <b>Активные банки ({len(enabled)}):</b> {bank_names}"
    )


@router.message(Command("number"))
async def cmd_number(message: Message, command: CommandObject) -> None:
    logger.info(f"Команда /number от user_id={message.from_user.id if message.from_user else None}")
    if not is_allowed(message):
        return

    arg = (command.args or "").strip()

    if not arg:
        current_phone = get_current_phone_from_base()
        await message.answer(
            f"📱 <b>Текущий номер для QR:</b> <code>{current_phone}</code>\n\n"
            "Чтобы изменить, отправьте:\n"
            "<code>/number 996555555555</code>\n\n"
            "Чтобы вернуть исходный номер из настроек:\n"
            "<code>/number reset</code>"
        )
        return

    if arg.lower() == "reset":
        save_custom_number(None)
        current_phone = get_current_phone_from_base()
        await message.answer(f"✅ Номер сброшен на исходный: <code>{current_phone}</code>")
        return

    digits = re.sub(r"\D", "", arg)
    if len(digits) == 10 and digits.startswith("0"):
        digits = "996" + digits[1:]
    elif len(digits) == 9:
        digits = "996" + digits

    if not re.fullmatch(r"996\d{9}", digits):
        await message.answer(
            "❌ Неверный формат номера.\n"
            "Введите номер в формате <code>996555555555</code> (12 цифр, начинается с 996)."
        )
        return

    save_custom_number(digits)
    await message.answer(f"✅ Номер получателя изменен на: <code>{digits}</code>")


@router.message(F.text)
async def handle_amount(message: Message, base_url: str = "") -> None:
    user_id = message.from_user.id if message.from_user else None
    logger.info(f"Сообщение '{message.text}' от user_id={user_id}")
    if not is_allowed(message):
        return

    text = message.text.strip().replace(" ", "").replace(",", ".")
    try:
        amount = float(text)
        if amount < 0:
            raise ValueError
    except ValueError:
        await message.answer("Введите корректную сумму числом (например: <code>500</code> или <code>1250.50</code>).")
        return

    if not BASE_ELQR:
        logger.error("Переменная окружения BASE_ELQR пуста!")
        await message.answer("Ошибка: в переменных окружения Vercel не задан <code>BASE_ELQR</code>.")
        return

    try:
        custom_phone = load_custom_number()
        payload = generate_elqr_payload(BASE_ELQR, amount, phone_override=custom_phone)
        no_amount_payload = generate_elqr_payload(
            BASE_ELQR, 0, phone_override=custom_phone, force_no_amount=True
        )
    except Exception as e:
        logger.error(f"Ошибка генерации ELQR payload: {e}\n{traceback.format_exc()}")
        await message.answer(f"Ошибка при разборе BASE_ELQR: <code>{e}</code>")
        return

    resolved_base_url = (PUBLIC_URL or base_url).rstrip("/")
    universal_url = UNIVERSAL_QR_PREFIX.format(payload=payload)
    qr_bytes = make_qr_image(universal_url)
    amount_label = f"{amount:,.2f} сом".replace(",", " ") if amount > 0 else "Свободная сумма"

    enabled_banks = get_enabled_banks()
    buttons_rows = [
        [InlineKeyboardButton(text="🌐 Выбрать любой банк (payqr.kg)", url=universal_url)]
    ]

    row = []
    for slug, name, deeplink_tpl, _, _ in enabled_banks:
        target_payload = no_amount_payload if slug == "bakai" else payload
        if deeplink_tpl.startswith("https://"):
            bank_url = deeplink_tpl.format(payload=target_payload)
        else:
            bank_url = f"{resolved_base_url}/pay?bank={slug}&qr={quote(target_payload)}"

        row.append(InlineKeyboardButton(text=name, url=bank_url))
        if len(row) == 2:
            buttons_rows.append(row)
            row = []
    if row:
        buttons_rows.append(row)

    caption = f"💳 <b>Счёт на оплату: {amount_label}</b>"
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons_rows)
    photo = BufferedInputFile(qr_bytes, filename=f"elqr_{int(amount)}.png")
    await message.answer_photo(photo=photo, caption=caption, reply_markup=keyboard)
    logger.info(f"QR-код на {amount} успешно отправлен пользователю {user_id}")


# --- FASTAPI APP (WEBHOOK + BANK REDIRECTOR + ДИАГНОСТИКА) ---

app = FastAPI()
dp = Dispatcher()
dp.include_router(router)


@app.get("/")
async def index():
    return PlainTextResponse("ELQR Bot & Redirector is running on Vercel.")


@app.get("/status")
async def status(request: Request):
    host = request.headers.get("host", "")
    info = {
        "bot_token_set": bool(BOT_TOKEN),
        "bot_token_preview": f"{BOT_TOKEN[:8]}..." if len(BOT_TOKEN) > 8 else "EMPTY",
        "base_elqr_set": bool(BASE_ELQR),
        "strip_merchant_name": STRIP_MERCHANT_NAME,
        "public_url": PUBLIC_URL or f"auto: https://{host}",
        "allowed_users": list(ALLOWED_USERS) if ALLOWED_USERS else "ALL",
        "enabled_banks_count": len(get_enabled_banks()),
        "logo_exists": LOGO_PATH.exists(),
        "telegram_webhook_info": None,
    }

    if BOT_TOKEN:
        bot = Bot(token=BOT_TOKEN)
        try:
            wh = await bot.get_webhook_info()
            info["telegram_webhook_info"] = {
                "url": wh.url,
                "pending_update_count": wh.pending_update_count,
                "last_error_date": str(wh.last_error_date) if wh.last_error_date else None,
                "last_error_message": wh.last_error_message,
            }
        except Exception as e:
            info["telegram_webhook_info"] = {"error": str(e)}
        finally:
            await bot.session.close()

    return JSONResponse(content=info)


@app.get("/set_webhook")
async def set_webhook(request: Request):
    if not BOT_TOKEN:
        return PlainTextResponse("BOT_TOKEN is not set", status_code=500)

    host = request.headers.get("host", "")
    base_url = PUBLIC_URL or f"https://{host}"
    webhook_url = f"{base_url}/webhook"

    bot = Bot(token=BOT_TOKEN)
    try:
        await bot.set_webhook(url=webhook_url, secret_token=WEBHOOK_SECRET, drop_pending_updates=True)
        wh = await bot.get_webhook_info()
        return PlainTextResponse(
            f"Webhook set to: {webhook_url}\n"
            f"Last error: {wh.last_error_message or 'None'}"
        )
    except Exception as e:
        logger.error(f"Ошибка установки вебхука: {e}\n{traceback.format_exc()}")
        return PlainTextResponse(f"Error setting webhook: {e}", status_code=500)
    finally:
        await bot.session.close()


@app.post("/webhook")
async def telegram_webhook(request: Request):
    if not BOT_TOKEN:
        return Response(status_code=500)

    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if WEBHOOK_SECRET and secret != WEBHOOK_SECRET:
        logger.warning(f"Неверный Secret Token: '{secret}'")
        return Response(status_code=403)

    host = request.headers.get("host", "")
    base_url = PUBLIC_URL or f"https://{host}"

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        data = await request.json()
        logger.info(f"Входящий update_id={data.get('update_id')}")
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update, base_url=base_url)
    except Exception as e:
        logger.error(f"Критическая ошибка при обработке update: {e}\n{traceback.format_exc()}")
    finally:
        await bot.session.close()

    return Response(status_code=200)


@app.get("/pay", response_class=HTMLResponse)
async def handle_bank_redirect(bank: str = "", qr: str = ""):
    if bank not in BANKS_BY_SLUG or not qr:
        return HTMLResponse("Неверная ссылка оплаты", status_code=400)

    _, name, deeplink_tpl, ios_url, android_url = BANKS_BY_SLUG[bank]
    target_deeplink = deeplink_tpl.format(payload=qr)
    fallback_web = UNIVERSAL_QR_PREFIX.format(payload=qr)

    safe_name = html.escape(name)
    safe_deeplink = html.escape(target_deeplink, quote=True)
    safe_ios = html.escape(ios_url or fallback_web, quote=True)
    safe_android = html.escape(android_url or fallback_web, quote=True)

    page = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Открытие {safe_name}...</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      min-height: 100vh; margin: 0; padding: 20px; text-align: center;
      background: #0f172a; color: #f8fafc;
    }}
    .btn {{
      display: inline-block; margin-top: 20px; padding: 14px 28px;
      background: #22c55e; color: #fff; text-decoration: none;
      border-radius: 12px; font-weight: 600; font-size: 16px;
    }}
    .sub {{ margin-top: 16px; font-size: 14px; color: #94a3b8; }}
    .sub a {{ color: #38bdf8; }}
  </style>
</head>
<body>
  <h2>Открываем {safe_name}...</h2>
  <p>Если приложение не открылось автоматически, нажмите кнопку ниже:</p>
  <a class="btn" href="{safe_deeplink}">Перейти в {safe_name}</a>
  <div class="sub">
    Нет приложения? <a id="storeLink" href="{safe_android}">Установить {safe_name}</a>
  </div>
  <script>
    const deeplink = "{safe_deeplink}";
    const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent);
    const storeUrl = isIOS ? "{safe_ios}" : "{safe_android}";
    document.getElementById("storeLink").href = storeUrl;

    window.location.href = deeplink;

    setTimeout(() => {{
      if (!document.hidden) {{
        window.location.href = storeUrl;
      }}
    }}, 2200);
  </script>
</body>
</html>"""
    return HTMLResponse(content=page)