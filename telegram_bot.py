import logging
import io
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from PIL import Image, ImageDraw, ImageFont

# --- 1. ЛОГИКА ГРУППИРОВКИ ---
def group_words_smart(text):
    """
    Группирует слова.
    Исключение: Если слов ровно 2 и одно из них короткое — не группируем.
    """
    words = text.strip().split()
    
    # --- НОВАЯ ЛОГИКА (ИСКЛЮЧЕНИЕ) ---
    if len(words) == 2:
        # Проверяем, есть ли среди них короткое (<= 2 букв)
        if len(words[0]) <= 2 or len(words[1]) <= 2:
            # Если да, возвращаем как есть, чтобы они встали на разные строки
            return words
    # ---------------------------------

    # Стандартная логика для остальных случаев
    i = 0
    while i < len(words):
        current_word = words[i]
        if len(current_word) <= 2 and len(words) > 1:
            if i == 0: 
                words[0] = current_word + " " + words[1]
                words.pop(1)
                continue
            elif i == len(words) - 1:
                words[i-1] = words[i-1] + " " + current_word
                words.pop(i)
                continue
            else:
                prev_word = words[i-1]
                next_word = words[i+1]
                if len(prev_word) < len(next_word):
                    words[i-1] = prev_word + " " + current_word
                    words.pop(i)
                    i -= 1 
                else:
                    words[i] = current_word + " " + next_word
                    words.pop(i+1)
                    continue 
        i += 1
    return words

# --- 2. ГЕНЕРАЦИЯ ИЗОБРАЖЕНИЯ ---
def generate_image_bytes(text):
    img_size = 512
    margin_side = 15
    line_padding = 10
    font_name = "impact.ttf"

    lines = group_words_smart(text)
    if not lines: return None

    count = len(lines)
    target_width = img_size - (margin_side * 2)
    
    # Логика высоты строк
    if count == 1:
        # Одиночное слово - 1/3 высоты, по центру
        row_height = img_size / 3
        current_y = (img_size - row_height) / 2
    else:
        # Много строк - делим высоту поровну
        margin_top_bottom = 20
        available_height = img_size - (margin_top_bottom * 2)
        total_padding = line_padding * (count - 1)
        row_height = (available_height - total_padding) / count
        current_y = margin_top_bottom

    final_img = Image.new("RGBA", (img_size, img_size), (255, 255, 255, 0))

    try:
        font = ImageFont.truetype(font_name, 200)
    except OSError:
        font = ImageFont.load_default()

    for line_text in lines:
        temp_img = Image.new("RGBA", (2000, 600), (255, 255, 255, 0))
        draw = ImageDraw.Draw(temp_img)
        draw.text((0, 0), line_text.upper(), font=font, fill=(0, 0, 0, 255))
        
        bbox = temp_img.getbbox()
        if bbox:
            cropped_text = temp_img.crop(bbox)
            original_w, original_h = cropped_text.size
            
            # Логика ширины:
            # Если букв <= 2 -> сохраняем пропорции, центрируем.
            # Если букв > 2 -> растягиваем на всю ширину.
            if len(line_text) <= 2:
                aspect_ratio = original_w / original_h
                new_width = int(row_height * aspect_ratio)
                if new_width > target_width: new_width = target_width
                x_pos = margin_side + (target_width - new_width) // 2
            else:
                new_width = int(target_width)
                x_pos = margin_side

            stretched = cropped_text.resize(
                (new_width, int(row_height)), 
                resample=Image.Resampling.LANCZOS
            )
            final_img.paste(stretched, (int(x_pos), int(current_y)), stretched)
        
        current_y += row_height + line_padding

    bio = io.BytesIO()
    final_img.save(bio, 'PNG')
    bio.seek(0)
    return bio

# --- 3. ТЕЛЕГРАМ БОТ ---
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Отправь текст для стикера.")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    if not user_text: return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action='upload_document')
    
    image_bio = generate_image_bytes(user_text)

    if image_bio:
        await update.message.reply_document(
            document=image_bio, 
            filename='sticker.png',
            caption="Готово"
        )
    else:
        await update.message.reply_text("Ошибка обработки.")

if __name__ == '__main__':
    TOKEN = "YOU_ARE_GAY" # <-- Вставьте токен
    
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text))

    print("Бот запущен...")
    application.run_polling()