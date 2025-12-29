import os
import logging
import asyncio
from datetime import datetime
from typing import List
import re

from pyrogram import Client, filters, idle
from pyrogram.errors import (
    FloodWait, UserAlreadyParticipant, InviteHashExpired,
    ChannelPrivate, UsernameNotOccupied, PeerIdInvalid
)
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

# ============ إعدادات التكوين ============
API_ID = os.environ.get("API_ID", "20874423")
API_HASH = os.environ.get("API_HASH", "d4591cdcf4aedcdddc75c91dfe26218e")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8577921231:AAGYHRFumZ6pPswc4yhZEI_xuRN5dzy77eQ")
SESSION_NAME = os.environ.get("SESSION_NAME", "auto_join_bot")

# إعدادات الأمان
MAX_LINKS_PER_REQUEST = 20
REQUEST_DELAY_SECONDS = 2
MAX_MEMBERS_PER_GROUP = 50000

# إعداد التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============ إنشاء التطبيق ============
app = Client(
    SESSION_NAME,
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)

# ============ وظائف المساعدة ============
def extract_links(text: str) -> List[str]:
    """استخراج روابط تلقرام من النص"""
    pattern = r'(https?://t\.me/(?:joinchat/)?[a-zA-Z0-9_]+)'
    links = re.findall(pattern, text)
    
    # تصفية الروابط المكررة والحفاظ على الترتيب
    unique_links = []
    seen = set()
    for link in links:
        if link not in seen:
            seen.add(link)
            unique_links.append(link)
    
    return unique_links[:MAX_LINKS_PER_REQUEST]

def create_progress_keyboard(success_count: int, total_count: int):
    """إنشاء زر تفاعلي يعرض التقدم"""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(
            f"✅ {success_count}/{total_count} منتهي",
            callback_data="progress"
        )
    ]])

# ============ معالجة الأوامر ============
@app.on_message(filters.command(["start", "help"]))
async def start_command(client: Client, message: Message):
    """ترحيب وتعليمات الاستخدام"""
    welcome_text = """
🚀 **مرحباً بك في بوت الانضمام الآلي**

**طريقة الاستخدام:**
1. أرسل قائمة روابط تلقرام
2. كل رابط في سطر منفصل
3. البوت سينضم تلقائياً

**مثال:**
https://t.me/Dron_saudi_arabia
https://t.me/Lawyers_saudi
https://t.me/HongqiSaudi

**ملاحظات أمان:**
- الحد الأقصى 20 رابط في كل مرة
- تأخير 2 ثانية بين كل رابط
- لا يتم تخزين أي بيانات شخصية

📌 **يمكنك إرسال الروابط الآن**
"""
    await message.reply_text(welcome_text)

@app.on_message(filters.command("join"))
async def join_command(client: Client, message: Message):
    """أمر الانضمام المباشر"""
    if not message.reply_to_message:
        await message.reply_text(
            "⚠️ **يرجى الرد على الرسالة التي تحتوي على الروابط**\n"
            "استخدم الأمر /join كرد على رسالة الروابط"
        )
        return
    
    await process_links(client, message.reply_to_message)

@app.on_message(filters.text & filters.private)
async def handle_text_messages(client: Client, message: Message):
    """معالجة الرسائل النصية العادية"""
    # تجاهل الأوامر
    if message.text.startswith('/'):
        return
    
    links = extract_links(message.text)
    
    if not links:
        await message.reply_text(
            "❌ **لم أجد روابط تلقرام في رسالتك**\n"
            "تأكد من إرسال روابط صحيحة مثل:\n"
            "https://t.me/Dron_saudi_arabia"
        )
        return
    
    await process_links(client, message, links)

# ============ الوظيفة الرئيسية للانضمام ============
async def process_links(client: Client, message: Message, links=None):
    """معالجة الروابط والانضمام إليها"""
    if links is None:
        links = extract_links(message.text)
    
    if not links:
        return
    
    total_links = len(links)
    success_count = 0
    failed_links = []
    
    # إرسال رسالة التقدم الأولية
    progress_msg = await message.reply_text(
        f"🔄 **جاري معالجة {total_links} رابط...**\n"
        "⏳ يرجى الانتظار...",
        reply_markup=create_progress_keyboard(0, total_links)
    )
    
    for index, link in enumerate(links, 1):
        try:
            result = await join_telegram_link(client, link)
            
            if result["success"]:
                success_count += 1
                status = "✅"
            else:
                failed_links.append({
                    "link": link,
                    "error": result["error"]
                })
                status = "❌"
            
            # تحديث رسالة التقدم
            await progress_msg.edit_text(
                f"🔄 **جاري المعالجة ({index}/{total_links})**\n"
                f"الرابط: `{link[:30]}...`\n"
                f"الحالة: {status}",
                reply_markup=create_progress_keyboard(success_count, total_links)
            )
            
            # تأخير بين الطلبات لتفادي الحظر
            if index < total_links:
                await asyncio.sleep(REQUEST_DELAY_SECONDS)
                
        except Exception as e:
            logger.error(f"خطأ غير متوقع: {e}")
            failed_links.append({
                "link": link,
                "error": str(e)
            })
    
    # إرسال التقرير النهائي
    await send_final_report(message, success_count, total_links, failed_links, progress_msg)

async def join_telegram_link(client: Client, link: str) -> dict:
    """الانضمام إلى رابط تلقرام مع معالجة الأخطاء"""
    try:
        # تنظيف الرابط
        clean_link = link.strip()
        
        # التحقق من نوع الرابط والانضمام
        if "/joinchat/" in clean_link:
            # رابط الدعوة المباشرة
            invite_hash = clean_link.split("/joinchat/")[-1]
            await client.join_chat(invite_hash)
        else:
            # معرف القناة/الجروب
            username = clean_link.split("/")[-1]
            await client.join_chat(username)
        
        logger.info(f"تم الانضمام بنجاح: {clean_link}")
        return {"success": True, "link": clean_link}
        
    except UserAlreadyParticipant:
        return {"success": True, "link": clean_link, "note": "مشترك بالفعل"}
    except InviteHashExpired:
        return {"success": False, "error": "انتهت صلاحية الرابط", "link": clean_link}
    except ChannelPrivate:
        return {"success": False, "error": "القناة خاصة", "link": clean_link}
    except UsernameNotOccupied:
        return {"success": False, "error": "المستخدم غير موجود", "link": clean_link}
    except FloodWait as e:
        wait_time = e.value
        logger.warning(f"FloodWait: الانتظار {wait_time} ثانية")
        await asyncio.sleep(wait_time)
        # إعادة المحاولة بعد الانتظار
        return await join_telegram_link(client, link)
    except PeerIdInvalid:
        return {"success": False, "error": "رابط غير صالح", "link": clean_link}
    except Exception as e:
        logger.error(f"خطأ في الانضمام: {e}")
        return {"success": False, "error": f"خطأ غير متوقع: {e}", "link": clean_link}

async def send_final_report(message: Message, success: int, total: int, 
                           failed: list, progress_msg: Message):
    """إرسال تقرير النتائج"""
    report_text = f"""
📊 **تقرير الانضمام**

✅ **النجاحات:** {success}
❌ **الفشل:** {len(failed)}
📋 **المجموع:** {total}

"""
    
    if failed:
        report_text += "**الروابط التي فشل الانضمام إليها:**\n"
        for item in failed[:5]:  # عرض أول 5 روابط فاشلة فقط
            report_text += f"• `{item['link'][:40]}...`\n"
            report_text += f"  السبب: {item['error']}\n\n"
        
        if len(failed) > 5:
            report_text += f"...و {len(failed)-5} أخرى\n"
    
    # أزرار تفاعلية
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🔄 إعادة المحاولة", callback_data="retry"),
        InlineKeyboardButton("🆘 المساعدة", callback_data="help")
    ]])
    
    await progress_msg.edit_text(
        report_text,
        reply_markup=keyboard,
        disable_web_page_preview=True
    )

# ============ معالجة الأزرار التفاعلية ============
@app.on_callback_query()
async def handle_callbacks(client: Client, callback_query):
    """معالجة نقرات الأزرار"""
    await callback_query.answer()
    
    if callback_query.data == "retry":
        await callback_query.message.edit_text("🔄 جاري إعادة المحاولة...")
        # يمكن إضافة منطق إعادة المحاولة هنا
    elif callback_query.data == "help":
        await start_command(client, callback_query.message)

# ============ التشغيل الرئيسي ============
async def main():
    """الدالة الرئيسية للتشغيل"""
    logger.info("جاري تشغيل البوت...")
    
    await app.start()
    logger.info("✅ البوت يعمل الآن")
    
    # معلومات البوت
    me = await app.get_me()
    logger.info(f"اسم البوت: @{me.username}")
    logger.info(f"ID البوت: {me.id}")
    
    # الانتظار للرسائل
    await idle()
    
    # إيقاف البوت
    await app.stop()
    logger.info("⏹️ تم إيقاف البوت")

if __name__ == "__main__":
    # تشغيل البوت
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("تم إيقاف البوت يدوياً")