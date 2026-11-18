import asyncio
import html
import io
import json
import os
import re
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import quote, unquote

import qrcode
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv
from PIL import Image

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "logo.png"
STATE_PATH = BASE_DIR / "state.json"

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
BASE_ELQR = os.getenv("BASE_ELQR", "")
PUBLIC_URL = os.getenv("PUBLIC_URL", "").rstrip("/")
WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))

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


class LogoUploadState(StatesGroup):
    waiting_for_logo = State()


# --- ХРАНЕНИЕ ТЕКУЩЕГО НОМЕРА ТЕЛЕФОНА ---

def load_custom_number() -> Optional[str]:
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            return data.get("phone")
        except Exception:
            return None
    return None


def save_custom_number(phone: Optional[str]) -> None:
    STATE_PATH.write_text(json.dumps({"phone": phone}, ensure_ascii=False), encoding="utf-8")


# --- РАБОТА С ELQR И TLV ---

def get_enabled_banks():
    enabled = []
    for env_key, bank_data in BANKS_CONFIG.items():
        val = os.getenv(env_key, "false").strip().lower()
        if val in ("1", "true", "yes", "on"):
            enabled.append(bank_data)
    return enabled


def crc16_ccitt_false(data: str) -> str:
    crc = 0xFFFF
    for byte in data.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def extract_raw_payload(base_link_or_payload: str) -> str:
    raw = base_link_or_payload.strip()
    if "#" in raw:
        raw = raw.split("#", 1)[1]
    return unquote(raw)


def parse_tlv_block(tlv_str: str) -> Dict[str, str]:
    tags: Dict[str, str] = {}
    i = 0
    while i < len(tlv_str):
        tag = tlv_str[i : i + 2]
        length = int(tlv_str[i + 2 : i + 4])
        value = tlv_str[i + 4 : i + 4 + length]
        tags[tag] = value
        i += 4 + length
    return tags


def build_tlv_block(tags: Dict[str, str], keys_order=None) -> str:
    keys = keys_order if keys_order is not None else list(tags.keys())
    return "".join(f"{tag}{len(tags[tag]):02d}{tags[tag]}" for tag in keys)


def get_current_phone_from_base() -> str:
    custom = load_custom_number()
    if custom:
        return custom
    try:
        raw = extract_raw_payload(BASE_ELQR)
        clean = re.sub(r"6304[0-9A-Fa-f]{4}$", "", raw)
        top_tags = parse_tlv_block(clean)
        if "32" in top_tags:
            sub_tags = parse_tlv_block(top_tags["32"])
            if "10" in sub_tags:
                return sub_tags["10"]
    except Exception:
        pass
    return "не определен"


def generate_elqr_payload(base_elqr: str, amount_som: float, phone_override: Optional[str] = None) -> str:
    raw = extract_raw_payload(base_elqr)
    clean_payload = re.sub(r"6304[0-9A-Fa-f]{4}$", "", raw)
    tags = parse_tlv_block(clean_payload)

    if phone_override and "32" in tags:
        sub_tags = parse_tlv_block(tags["32"])
        sub_tags["10"] = phone_override
        tags["32"] = build_tlv_block(sub_tags)

    if amount_som > 0:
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
    body_with_crc = body + "6304"
    return body_with_crc + crc16_ccitt_false(body_with_crc)


# --- ГЕНЕРАЦИЯ QR С КРУПНЫМ ЛОГОТИПОМ ---

def make_qr_image(data: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=14,
        border=3,
    )
    qr.add_data(data)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    if LOGO_PATH.exists():
        try:
            logo = Image.open(LOGO_PATH).convert("RGBA")

            bbox = logo.getbbox()
            if bbox:
                logo = logo.crop(bbox)

            qr_w, qr_h = qr_img.size

            max_logo_size = int(qr_w * 0.28)
            logo.thumbnail((max_logo_size, max_logo_size), Image.Resampling.LANCZOS)
            logo_w, logo_h = logo.size

            logo_x = (qr_w - logo_w) // 2
            logo_y = (qr_h - logo_h) // 2

            alpha = logo.split()[3]
            white_cutout = Image.new("RGBA", (logo_w, logo_h), (255, 255, 255, 255))
            qr_img.paste(white_cutout, (logo_x, logo_y), mask=alpha)
            qr_img.alpha_composite(logo, (logo_x, logo_y))
        except Exception as e:
            print(f"Не удалось наложить logo.png: {e}")

    final_img = qr_img.convert("RGB")
    buf = io.BytesIO()
    final_img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# --- ВЕБ-РЕДИРЕКТОР ДЛЯ ОТКРЫТИЯ БАНКОВ ---

async def handle_bank_redirect(request: web.Request) -> web.Response:
    slug = request.query.get("bank", "")
    payload = request.query.get("qr", "")

    if slug not in BANKS_BY_SLUG or not payload:
        return web.Response(text="Неверная ссылка оплаты", status=400)

    _, name, deeplink_tpl, ios_url, android_url = BANKS_BY_SLUG[slug]
    target_deeplink = deeplink_tpl.format(payload=payload)
    fallback_web = f"https://pay.payqr.kg/#{payload}"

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
    return web.Response(text=page, content_type="text/html")


# --- TELEGRAM BOT ---

router = Router()


def is_allowed(message: Message) -> bool:
    if not ALLOWED_USERS:
        return True
    return bool(message.from_user and message.from_user.id in ALLOWED_USERS)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    if not is_allowed(message):
        return
    await state.clear()

    enabled = get_enabled_banks()
    bank_names = ", ".join(b[1] for b in enabled) if enabled else "не выбраны"
    current_phone = get_current_phone_from_base()
    logo_status = "установлен ✅" if LOGO_PATH.exists() else "не загружен"

    await message.answer(
        "<b>Генератор ELQR-ссылок и QR-кодов</b>\n\n"
        "• Отправьте сумму в сомах (например: <code>1500</code> или <code>250.50</code>).\n"
        "• Отправьте <code>0</code> для QR со свободной суммой.\n"
        "• Сменить номер получателя: <code>/number 996555555555</code>\n"
        "• Загрузить логотип для QR: <code>/logo</code>\n\n"
        f"📱 <b>Текущий номер:</b> <code>{current_phone}</code>\n"
        f"🖼 <b>Логотип:</b> {logo_status}\n"
        f"🏦 <b>Активные банки ({len(enabled)}):</b> {bank_names}"
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    if not is_allowed(message):
        return
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Нет активных действий для отмены.")
        return
    await state.clear()
    await message.answer("❌ Действие отменено.")


@router.message(Command("logo"))
async def cmd_logo(message: Message, command: CommandObject, state: FSMContext) -> None:
    if not is_allowed(message):
        return

    arg = (command.args or "").strip().lower()
    if arg in ("delete", "remove", "reset"):
        await state.clear()
        if LOGO_PATH.exists():
            LOGO_PATH.unlink()
            await message.answer("🗑 Логотип удален. Теперь QR-коды будут генерироваться без него.")
        else:
            await message.answer("Логотип и так не установлен.")
        return

    await state.set_state(LogoUploadState.waiting_for_logo)
    await message.answer(
        "🖼 <b>Отправьте логотип в формате PNG</b>\n\n"
        "💡 <i>Совет: отправляйте картинку <b>как файл (без сжатия)</b>, чтобы сохранился прозрачный фон.</i>\n\n"
        "• Для удаления текущего логотипа: <code>/logo delete</code>\n"
        "• Для отмены: <code>/cancel</code>"
    )


@router.message(LogoUploadState.waiting_for_logo, F.document)
async def handle_logo_document(message: Message, bot: Bot, state: FSMContext) -> None:
    if not is_allowed(message):
        return

    doc = message.document
    if not doc:
        return

    mime = (doc.mime_type or "").lower()
    filename = (doc.file_name or "").lower()

    if mime != "image/png" and not filename.endswith(".png"):
        await message.answer(
            "❌ Нужен файл строго в формате <b>PNG</b> (<code>.png</code>).\n"
            "Отправьте PNG-файл или введите <code>/cancel</code> для отмены."
        )
        return

    buf = io.BytesIO()
    await bot.download(doc, destination=buf)
    buf.seek(0)

    try:
        img = Image.open(buf)
        img.verify()  # Проверяем, что файл не битый
        buf.seek(0)
        img = Image.open(buf).convert("RGBA")
        img.save(LOGO_PATH, format="PNG")
    except Exception as e:
        await message.answer(f"❌ Не удалось прочитать изображение: <code>{e}</code>")
        return

    await state.clear()

    # Генерируем тестовый QR-код, чтобы сразу показать результат
    sample_data = generate_elqr_payload(BASE_ELQR, 0, phone_override=load_custom_number()) if BASE_ELQR else "ELQR_TEST"
    qr_bytes = make_qr_image(sample_data)
    photo = BufferedInputFile(qr_bytes, filename="logo_preview.png")

    await message.answer_photo(
        photo=photo,
        caption="✅ <b>Логотип обновлен!</b> Вот как теперь выглядит ваш QR-код.",
    )


@router.message(LogoUploadState.waiting_for_logo, F.photo)
async def handle_logo_photo(message: Message, bot: Bot, state: FSMContext) -> None:
    if not is_allowed(message):
        return

    # Если пользователь отправил картинку как обычное фото (сжатое), всё равно принимаем и конвертируем в PNG
    photo_obj = message.photo[-1]
    buf = io.BytesIO()
    await bot.download(photo_obj, destination=buf)
    buf.seek(0)

    try:
        img = Image.open(buf).convert("RGBA")
        img.save(LOGO_PATH, format="PNG")
    except Exception as e:
        await message.answer(f"❌ Не удалось обработать фото: <code>{e}</code>")
        return

    await state.clear()

    sample_data = generate_elqr_payload(BASE_ELQR, 0, phone_override=load_custom_number()) if BASE_ELQR else "ELQR_TEST"
    qr_bytes = make_qr_image(sample_data)
    preview = BufferedInputFile(qr_bytes, filename="logo_preview.png")

    await message.answer_photo(
        photo=preview,
        caption=(
            "✅ <b>Логотип сохранен!</b>\n"
            "<i>Примечание: вы отправили сжатое фото (без прозрачности). Если нужен прозрачный фон, отправьте файл через /logo как «Документ».</i>"
        ),
    )


@router.message(LogoUploadState.waiting_for_logo)
async def handle_logo_invalid(message: Message) -> None:
    if not is_allowed(message):
        return
    await message.answer(
        "Пожалуйста, отправьте изображение в формате <b>PNG</b> (файлом или фото) либо напишите <code>/cancel</code>."
    )


@router.message(Command("number"))
async def cmd_number(message: Message, command: CommandObject, state: FSMContext) -> None:
    if not is_allowed(message):
        return
    await state.clear()

    arg = (command.args or "").strip()

    if not arg:
        current_phone = get_current_phone_from_base()
        await message.answer(
            f"📱 <b>Текущий номер для QR:</b> <code>{current_phone}</code>\n\n"
            "Чтобы изменить, отправьте:\n"
            "<code>/number 996555555555</code>\n\n"
            "Чтобы вернуть исходный номер из .env:\n"
            "<code>/number reset</code>"
        )
        return

    if arg.lower() == "reset":
        save_custom_number(None)
        current_phone = get_current_phone_from_base()
        await message.answer(f"✅ Номер сброшен на исходный из .env: <code>{current_phone}</code>")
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
async def handle_amount(message: Message) -> None:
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
        await message.answer("Ошибка: в файле <code>.env</code> не задан параметр <code>BASE_ELQR</code>.")
        return

    try:
        custom_phone = load_custom_number()
        payload = generate_elqr_payload(BASE_ELQR, amount, phone_override=custom_phone)
    except Exception as e:
        await message.answer(f"Ошибка при разборе BASE_ELQR: <code>{e}</code>")
        return

    universal_url = f"https://pay.payqr.kg/#{payload}"
    qr_bytes = make_qr_image(payload)
    amount_label = f"{amount:,.2f} сом".replace(",", " ") if amount > 0 else "Свободная сумма"

    enabled_banks = get_enabled_banks()
    buttons_rows = [
        [InlineKeyboardButton(text="🌐 Выбрать любой банк (payqr.kg)", url=universal_url)]
    ]

    if PUBLIC_URL:
        row = []
        for slug, name, deeplink_tpl, _, _ in enabled_banks:
            if deeplink_tpl.startswith("https://"):
                bank_url = deeplink_tpl.format(payload=payload)
            else:
                bank_url = f"{PUBLIC_URL}/pay?bank={slug}&qr={quote(payload)}"

            row.append(InlineKeyboardButton(text=name, url=bank_url))
            if len(row) == 2:
                buttons_rows.append(row)
                row = []
        if row:
            buttons_rows.append(row)
    else:
        for slug, name, deeplink_tpl, _, _ in enabled_banks:
            if deeplink_tpl.startswith("https://"):
                bank_url = deeplink_tpl.format(payload=payload)
                buttons_rows.append([InlineKeyboardButton(text=name, url=bank_url)])

    caption = f"💳 <b>Счёт на оплату: {amount_label}</b>"

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons_rows)
    photo = BufferedInputFile(qr_bytes, filename=f"elqr_{int(amount)}.png")
    await message.answer_photo(photo=photo, caption=caption, reply_markup=keyboard)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN в .env")

    app = web.Application()
    app.router.add_get("/pay", handle_bank_redirect)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, WEB_HOST, WEB_PORT)
    await site.start()
    print(f"Веб-редиректор запущен на http://{WEB_HOST}:{WEB_PORT}/pay")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())