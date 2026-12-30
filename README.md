# CRIMSON CARDS — Discord Bot

بوت تجميع بطاقات وتفاعل لسيرفر Discord، مستوحى من فكرة الصور المرفقة، مع هوية Crimson حمراء/داكنة.

## الموجود في النسخة الأولى
- `/draw` سحب بطاقة مع وقت انتظار.
- `/mycards` عرض بطاقاتك وأرقامها.
- `/assign` تعيين بطاقة تظهر في الخريطة.
- `/delete` حذف بطاقة.
- `/protect` حماية بطاقة من السرقة لمدة ساعة.
- `/battle` قتال بين البطاقات النشطة؛ الفائز يحصل على 10 نقاط.
- `/steal` محاولة سرقة بنسبة نجاح 35%.
- `/gift` إهداء بطاقة.
- `/profile` الملف الشخصي.
- `/leaderboard` صدارة النقاط.
- `/map` خريطة البطاقات المعيّنة.
- `/vote` تصويت إداري لاختيار عالم/ثيم البطاقات.
- `/event` إعلان فعالية إداري.
- `/help` قائمة الأوامر.

## التشغيل
1. ثبّت Python 3.10 أو أحدث.
2. افتح مجلد المشروع في الطرفية ونفّذ:
   `pip install -r requirements.txt`
3. انسخ `.env.example` إلى `.env` وضع توكن البوت في `DISCORD_TOKEN`.
4. من Discord Developer Portal أنشئ تطبيقاً ثم Bot، وانسخ التوكن.
5. ادعُ البوت إلى السيرفر مع صلاحيات `bot` و`applications.commands`، وصلاحيات إرسال الرسائل والتضمينات وقراءة سجل الرسائل.
6. شغّل:
   `python bot.py`

## تخصيص البطاقات
عدّل `cards.json`. كل بطاقة تحتاج:
`name`, `rarity`, `power`.
الندرات المدعومة: عادي، نادر، ملحمي، أسطوري.

## ملاحظات
- قاعدة البيانات SQLite تُنشأ تلقائياً باسم `crimson_cards.db`.
- الأوامر تظهر كأوامر Slash بعد مزامنتها. قد يستغرق ظهورها بعض الوقت.
- هذه نسخة تأسيسية قابلة للتوسعة؛ لا تحتوي بعد على لوحة ويب أو صور بطاقات مولّدة أو نظام مواسم/متجر.
- لا تضع توكن البوت في أي مكان عام أو ترسله لأحد.


## Important security note
Never share your Discord bot token in chat, screenshots, or public repositories. Keep it only in your private `.env` file. If it is exposed, reset it in the Developer Portal immediately.
