#!/data/data/com.termux/files/usr/bin/python3
# -*- coding: utf-8 -*-
"""
باطریسازی بارزان - برنامه منوی متنی برای Termux
قابلیت‌ها:
 - نمایش فهرست خدمات
 - نوبت‌گیری روزانه (ساعات 09 تا 21، هر نوبت یک ساعت)
 - ذخیره نوبت‌ها در bookings.json و جلوگیری از دو رزرو همزمان با قفل فایل
 - شماره تماس که با Termux API تماس واقعی برقرار می‌کند
"""

import os
import sys
import json
import datetime
import subprocess
from filelock import FileLock

# تنظیمات
BOOKING_FILE = os.path.expanduser("~/.barzan_bookings.json")
LOCK_FILE = BOOKING_FILE + ".lock"
PHONE_NUMBER = "09904416034"
APP_NAME = "باطریسازی بارزان"

SERVICES = [
    ("سرویس کامل تنظیم موتور", "780,000 تومان"),
    ("تعویض باتری", "100,000 تومان"),
    ("دیاگ", "100,000 تومان"),
    ("سیم کشی", "2,000,000 تومان"),
    ("تعویض جعبه فیوز داخل کاپوت", "700,000 تومان"),
    ("تست باتری", "100,000 تومان"),
    ("تنظیم چراغ", "80,000 تومان"),
    ("نصب چراغ", "300,000 تومان"),
    ("نصب لامپ", "100,000 تومان"),
    ("تعویض رودری", "890,000 تومان"),
]

# زمان‌بندی: از 09:00 تا 21:00 (آخرین نوبت: 20:00-21:00)
START_HOUR = 9
END_HOUR = 21  # exclusive upper bound for creating slots, we'll create slots START..END-1

# اطمینان از وجود فایل رزرو
def ensure_booking_file():
    if not os.path.exists(BOOKING_FILE):
        with open(BOOKING_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=2)

# خواندن رزروها
def read_bookings():
    ensure_booking_file()
    with FileLock(LOCK_FILE):
        with open(BOOKING_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}

# نوشتن رزروها (با قفل)
def write_bookings(data):
    ensure_booking_file()
    with FileLock(LOCK_FILE):
        with open(BOOKING_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

# نمایش منوی اصلی
def main_menu():
    while True:
        print("\n" + "="*30)
        print(f"  {APP_NAME}")
        print("="*30)
        print("1) خدمات")
        print("2) نوبت گیری")
        print("3) شماره تماس")
        print("0) خروج")
        choice = input("انتخاب کنید: ").strip()
        if choice == "1":
            show_services()
        elif choice == "2":
            booking_menu()
        elif choice == "3":
            call_contact()
        elif choice == "0":
            print("خروج. روز خوبی داشته باشید!")
            sys.exit(0)
        else:
            print("ورودی نامعتبر. دوباره تلاش کنید.")

# نمایش لیست خدمات
def show_services():
    print("\n--- فهرست خدمات ---\n")
    for idx, (title, price) in enumerate(SERVICES, start=1):
        print(f"{idx}. {title} — {price}\n")
    print("جهت خدمات دیگه حضوری مراجعه کنید")
    input("\nبرای بازگشت به منو کلیدی بزنید...")

# منوی نوبت گیری
def booking_menu():
    print("\n--- نوبت گیری ---")
    print("قوانین: هر روز از ساعت 09:00 تا 21:00 نوبت موجود است. هر نفر یک نوبت انتخاب می‌کند.")
    bookings = read_bookings()

    # گرفتن تاریخ از کاربر (فرمت YYYY-MM-DD)
    today = datetime.date.today()
    print(f"امروز: {today.isoformat()}")
    date_str = input("تاریخ را وارد کنید (YYYY-MM-DD) یا Enter برای امروز: ").strip()
    if date_str == "":
        date_obj = today
    else:
        try:
            date_obj = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            print("فرمت تاریخ نامعتبر. برگشت به منوی اصلی.")
            return

    date_key = date_obj.isoformat()
    # اطمینان از ساختار
    if date_key not in bookings:
        bookings[date_key] = {}

    # نمایش اسلات‌ها
    print(f"\nنوبت‌های موجود برای {date_key}:\n")
    for h in range(START_HOUR, END_HOUR):
        slot = f"{h:02d}:00 - {h+1:02d}:00"
        occupied = bookings[date_key].get(str(h))
        status = f"رزرو شده توسط: {occupied['name']}" if occupied else "آزاد"
        print(f"{h}. {slot} — {status}")

    # انتخاب ساعت
    sel = input("\nبرای رزرو شماره ساعت را وارد کنید (مثلاً 9) یا Enter برای بازگشت: ").strip()
    if sel == "":
        return
    try:
        sel_h = int(sel)
    except ValueError:
        print("ورودی نامعتبر.")
        return
    if sel_h < START_HOUR or sel_h >= END_HOUR:
        print("ساعت خارج از محدوده.")
        return

    # دوباره خواندن رزروها پیش از ثبت (برای جلوگیری از رقابت)
    bookings = read_bookings()
    if date_key not in bookings:
        bookings[date_key] = {}

    if str(sel_h) in bookings[date_key]:
        print("متأسفانه این نوبت قبلاً رزرو شده است. لطفاً یک نوبت دیگر انتخاب کنید.")
        return

    # گرفتن اطلاعات رزروشونده
    name = input("نام شما: ").strip()
    phone = input("شماره تماس شما (برای تایید نوبت): ").strip()
    if name == "" or phone == "":
        print("اطلاعات ناقص. رزرو کنسل شد.")
        return

    # ثبت رزرو با قفل
    try:
        with FileLock(LOCK_FILE, timeout=5):
            data = read_bookings()  # read again under lock
            if date_key not in data:
                data[date_key] = {}
            if str(sel_h) in data[date_key]:
                print("متأسفانه در همین لحظه نوبت گرفته شده است.")
                return
            data[date_key][str(sel_h)] = {
                "name": name,
                "phone": phone,
                "timestamp": datetime.datetime.now().isoformat()
            }
            write_bookings(data)
    except Exception as e:
        print("خطا در ثبت نوبت:", e)
        return

    print(f"نوبت شما برای {date_key} ساعت {sel_h}:00 ثبت شد. با تشکر {name}!")

# تابع تماس واقعی — ابتدا تلاش می‌کنیم termux-telephony-call را اجرا کنیم،
# در صورت عدم وجود، از termux-open-url tel: استفاده می‌کنیم.
def call_contact():
    print("\nدر حال آماده‌سازی تماس با شماره:", PHONE_NUMBER)
    # گزینه پرسش برای تایید قبل از تماس
    ok = input("آیا می‌خواهید تماس گرفته شود؟ (y/N): ").strip().lower()
    if ok != "y":
        print("تماس لغو شد.")
        return

    # تلاش برای اجرای termux-telephony-call
    try:
        subprocess.run(["termux-telephony-call", PHONE_NUMBER], check=True)
        # در این حالت، فرمان خروج از برنامه (اپ) اجرا شود
        print("در حال انتقال به برنامه تماس...")
        sys.exit(0)
    except FileNotFoundError:
        # اگر termux-telephony-call نصب نیست، از termux-open-url استفاده می‌کنیم
        try:
            subprocess.run(["termux-open-url", f"tel:{PHONE_NUMBER}"], check=True)
            print("در حال باز کردن شماره در اپ تماس...")
            sys.exit(0)
        except Exception as e:
            print("خطا در اجرای دستور تماس:", e)
            print("لطفاً مطمئن شوید بسته termux-api و اپ Termux:API نصب و مجوزها اعطا شده‌اند.")
    except subprocess.CalledProcessError as e:
        print("فرمان تماس با خطا مواجه شد:", e)
        print("لطفاً مجوزهای تماس را بررسی کنید.")

if __name__ == "__main__":
    # فایل رزرو را ایجاد/اطمینان می‌کنیم
    ensure_booking_file()
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\nخروج. خداحافظ!")
        sys.exit(0)
