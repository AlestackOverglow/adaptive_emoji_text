import logging
import io
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from PIL import Image, ImageDraw, ImageFont

# --- 1. ЛОГИКА ГРУППИРОВКИ ---
def group_words_smart(text):
    words = text.strip().split()
    
    # Исключение для двух слов (чтобы Hi Bro были на разных строках)
    if len(words) == 2:
        if len(words[0]) <= 2 or len(words[1]) <= 2:
            return words

    i = 0
    while i < len(words):
        current_word = words[i]
        # Если слово короткое (<=2) и есть с кем объединить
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

# --- 2. ГЕНЕРАЦИЯ ---
def generate_image_bytes(text):
    img_size = 512
    margin_side = 20
    line_padding = 10
    font_name = "impact.ttf"

    lines = group_words_smart(text)
    if not lines: return None

    count = len(lines)
    target_width = img_size - (margin_side * 2)
    
    # Расчет высоты строк
    if count == 1:
        row_height = img_size / 3
        current_y = (img_size - row_height) / 2
    else:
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
        temp_w, temp_h = 2000, 600
        temp_img = Image.new("RGBA", (temp_w, temp_h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(temp_img)
        
        center_x = temp_w / 2
        
        # --- ИЗМЕНЕНИЕ: Убрали .upper(), теперь текст как есть ---
        draw.text((center_x, temp_h / 2), line_text, font=font, fill=(0, 0, 0, 255), anchor="mm")
        
        bbox = temp_img.getbbox()
        
        if bbox:
            # Оптическая центровка по горизонтали
            dist_left = center_x - bbox[0]
            dist_right = bbox[2] - center_x
            max_dist = max(dist_left, dist_right)
            
            crop_x1 = center_x - max_dist
            crop_x2 = center_x + max_dist
            
            # По вертикали режем плотно (bbox[1] и bbox[3])
            crop_y1 = bbox[1]
            crop_y2 = bbox[3]
            
            cropped_text = temp_img.crop((crop_x1, crop_y1, crop_x2, crop_y2))
            original_w, original_h = cropped_text.size
            
            # Логика масштабирования
            if len(line_text) <= 2:
                # Короткие: сохраняем пропорции
                aspect_ratio = original_w / original_h
                new_width = int(row_height * aspect_ratio)
                if new_width > target_width: 
                    new_width = target_width
                x_pos = margin_side + (target_width - new_width) // 2
            else:
                # Длинные: растягиваем на ширину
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

# --- 3. ЗАПУСК ---
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Бот готов. Пиши текст с большой или маленькой буквы.")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    if not user_text: return
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action='upload_document')
    image_bio = generate_image_bytes(user_text)
    if image_bio:
        await update.message.reply_document(document=image_bio, filename='sticker.png', caption="Готово")
    else:
        await update.message.reply_text("Ошибка.")

if __name__ == '__main__':
    TOKEN = "YOU_ARE_GUY" # <--- ТОКЕН БОТА
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text))
    print("Бот запущен...")
    application.run_polling()