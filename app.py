import os
import random
import sqlite3
import string
import uuid
from datetime import datetime, timedelta

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, joinedload, relationship, sessionmaker
from werkzeug.utils import secure_filename

DATABASE_URL = "sqlite:///example.db"

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False)
    full_name = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class VerificationCode(Base):
    __tablename__ = "verification_codes"
    id = Column(Integer, primary_key=True)
    email = Column(String, nullable=False, index=True)
    code = Column(String, nullable=False)
    expires_at = Column(DateTime, nullable=False)


class Doctor(Base):
    __tablename__ = "doctors"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    specialty = Column(String, nullable=False)
    photo_path = Column(String, nullable=True)
    slots = relationship("Slot", back_populates="doctor")


class Slot(Base):
    __tablename__ = "slots"
    id = Column(Integer, primary_key=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    is_booked = Column(Boolean, default=False)
    doctor = relationship("Doctor", back_populates="slots")
    appointment = relationship("Appointment", back_populates="slot", uselist=False)


class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    slot_id = Column(Integer, ForeignKey("slots.id"), nullable=False)
    pet_name = Column(String, nullable=False)
    reason = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    slot = relationship("Slot", back_populates="appointment")


class Pet(Base):
    __tablename__ = "pets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    species = Column(String, nullable=False)
    birth_date = Column(Date, nullable=False)


class News(Base):
    __tablename__ = "news"
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    body = Column(String, nullable=False)
    image_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "vet-clinic-dev-key")
app.config["UPLOAD_FOLDER"] = os.path.join("static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

SUPPORTED_LANGUAGES = {
    "uk": "Українська",
    "de": "Deutsch",
}

TRANSLATIONS = {
    "uk": {
        "site_name": "ВетКлініка",
        "nav_home": "Головна",
        "nav_appointments": "Запис",
        "nav_news": "Новини",
        "nav_admin": "Адмін",
        "nav_menu": "Меню",
        "nav_register": "Реєстрація",
        "nav_logout": "Вийти",
        "nav_profile": "Профіль",
        "news_back": "Повернутися до новин",
        "profile_title": "Мій профіль",
        "profile_subtitle": "Додайте улюбленця та переглядайте записи на прийом.",
        "profile_contact": "Мої дані",
        "profile_full_name": "Ім'я та прізвище",
        "profile_phone": "Телефон",
        "profile_email": "Пошта",
        "profile_save": "Зберегти дані",
        "profile_pets": "Мої улюбленці",
        "profile_add_pet": "Додати улюбленця",
        "profile_pet_name": "Ім'я улюбленця",
        "profile_pet_species": "Вид",
        "profile_pet_birth": "Дата народження",
        "profile_pet_save": "Зберегти",
        "profile_no_pets": "Поки що немає улюбленців.",
        "profile_appointments": "Мої записи",
        "profile_no_appointments": "Поки що немає записів.",
        "species_cat": "Кіт",
        "species_dog": "Собака",
        "species_bird": "Птах",
        "species_other": "Інше",
        "admin_overview": "Огляд",
        "admin_doctors": "Лікарі",
        "admin_slots": "Слоти",
        "admin_news": "Новини",
        "admin_image": "Зображення",
        "admin_actions": "Дії",
        "admin_edit": "Редагувати",
        "admin_delete": "Видалити",
        "admin_save": "Зберегти",
        "admin_cancel": "Скасувати",
        "admin_status": "Статус",
        "admin_mark_free": "Зробити вільним",
        "admin_mark_busy": "Позначити як зайнятий",
        "admin_remove_image": "Прибрати зображення",
        "admin_doctor_photo": "Фото лікаря",
        "admin_remove_photo": "Прибрати фото",
        "admin_add_appointment": "Додати запис",
        "admin_select_client": "Клієнт",
        "admin_select_pet": "Улюбленець",
        "admin_select_slot": "Слот",
        "admin_reason": "Причина візиту",
        "flash_image_invalid": "Дозволені лише зображення JPG, PNG або WEBP.",
        "flash_doctor_deleted": "Лікаря видалено.",
        "flash_doctor_updated": "Дані лікаря оновлено.",
        "flash_slot_deleted": "Слот видалено.",
        "flash_slot_status": "Статус слоту оновлено.",
        "flash_news_deleted": "Новину видалено.",
        "flash_news_updated": "Новину оновлено.",
        "flash_pet_added": "Улюбленця додано.",
        "flash_pet_required": "Вкажіть ім'я та дату народження.",
        "flash_pet_select": "Оберіть улюбленця для запису.",
        "flash_pet_updated": "Дані улюбленця оновлено.",
        "flash_pet_deleted": "Улюбленця видалено.",
        "flash_profile_updated": "Дані профілю оновлено.",
        "flash_profile_invalid": "Перевірте ім'я, телефон та пошту.",
        "flash_appointment_deleted": "Запис видалено.",
        "flash_appointment_updated": "Запис оновлено.",
        "flash_appointment_added": "Запис створено.",
        "flash_appointment_invalid": "Оберіть лікаря, клієнта, улюбленця та слот.",
        "footer_title": "Тиха допомога для улюбленців",
        "footer_text": "Приймаємо з турботою, без поспіху та з прозорим графіком.",
        "footer_phone": "+49 30 1234 5678",
        "footer_address": "вул. Спокійна, 18",
        "hero_eyebrow": "Ветеринарна клініка",
        "hero_title": "Запис без метушні. Команда, якій довіряють.",
        "hero_lead": "Зручний розклад, сучасні кабінети й акуратний підхід до кожного улюбленця.",
        "hero_cta": "Записатися",
        "hero_news": "Читати новини",
        "hero_card_title": "Найближчі вікна",
        "hero_card_text": "Показуємо доступний час конкретного лікаря.",
        "hero_point_one": "Вибір спеціаліста",
        "hero_point_two": "Прозорі причини візиту",
        "hero_point_three": "Підтвердження поштою",
        "stats_years": "12 років",
        "stats_years_text": "Досвід і постійна команда",
        "stats_doctors": "3 лікарі",
        "stats_doctors_text": "Спеціалісти різних профілів",
        "stats_days": "5 днів",
        "stats_days_text": "Актуальний графік наперед",
        "news_fresh": "Свіжі новини",
        "news_all": "Усі новини",
        "appointments_title": "Запис до лікаря",
        "appointments_subtitle": "Оберіть спеціаліста та забронюйте вільний час.",
        "appointments_doctor_label": "Лікар",
        "appointments_doctor_placeholder": "Оберіть лікаря",
        "appointments_empty": "Оберіть лікаря, щоб побачити доступний час.",
        "appointments_no_slots": "Немає вільних слотів. Спробуйте пізніше.",
        "appointments_pet_placeholder": "Ім'я улюбленця",
        "appointments_reason_placeholder": "Причина візиту",
        "appointments_book": "Забронювати",
        "appointments_select": "Оберіть лікаря",
        "appointments_choose_doctor": "Обрати лікаря",
        "appointments_change_doctor": "Обрати іншого лікаря",
        "appointments_add_pet": "Додати улюбленця",
        "appointments_pet_required": "Оберіть улюбленця зі списку.",
        "modal_add_pet": "Додати улюбленця",
        "modal_save_pet": "Зберегти улюбленця",
        "news_title": "Новини",
        "news_subtitle": "Усі зміни в роботі клініки та корисні матеріали.",
        "register_title": "Реєстрація",
        "register_subtitle": "Ми надішлемо код підтвердження на пошту.",
        "register_email": "Email",
        "register_cta": "Отримати код",
        "register_hint": "Код показується в консолі сервера для демо-режиму.",
        "verify_title": "Підтвердіть пошту",
        "verify_subtitle": "Код надіслано на {email}. Він діє 10 хвилин.",
        "verify_code": "Код",
        "verify_cta": "Підтвердити",
        "admin_login_title": "Адмінпанель",
        "admin_login_subtitle": "Введіть пароль для доступу.",
        "admin_password": "Пароль",
        "admin_login_cta": "Увійти",
        "admin_title": "Адмінпанель",
        "admin_subtitle": "Керування спеціалістами, розкладом і новинами.",
        "admin_add_doctor": "Додати лікаря",
        "admin_name": "Ім'я",
        "admin_name_placeholder": "Ім'я та прізвище",
        "admin_specialty": "Спеціалізація",
        "admin_specialty_placeholder": "Терапевт",
        "admin_add": "Додати",
        "admin_add_slot": "Додати слот",
        "admin_select_doctor": "Оберіть лікаря",
        "admin_datetime": "Дата та час",
        "admin_datetime_placeholder": "2025-02-10 14:00",
        "admin_publish": "Опублікувати",
        "admin_add_news": "Опублікувати новину",
        "admin_title_label": "Заголовок",
        "admin_title_placeholder": "Новина",
        "admin_body_label": "Текст",
        "admin_body_placeholder": "Короткий анонс",
        "admin_upcoming_slots": "Найближчі слоти",
        "admin_latest_appointments": "Останні записи",
        "admin_no_appointments": "Поки що немає записів.",
        "status_free": "Вільно",
        "status_busy": "Зайнято",
        "flash_verify_first": "Спочатку підтвердіть пошту, щоб записатися.",
        "flash_slot_unavailable": "Слот уже недоступний. Оберіть інший час.",
        "flash_fill_fields": "Заповніть ім'я улюбленця та причину візиту.",
        "flash_booked": "Запис підтверджено. Чекаємо на вас!",
        "flash_email_invalid": "Введіть коректний email.",
        "flash_code_sent": "Код надіслано на пошту. Перевірте вхідні.",
        "flash_code_invalid": "Невірний код. Спробуйте ще раз.",
        "flash_code_expired": "Термін дії коду минув. Запросіть новий.",
        "flash_verified": "Пошту підтверджено. Можна записуватися.",
        "flash_admin_password": "Невірний пароль адміністратора.",
        "flash_doctor_added": "Лікаря додано.",
        "flash_doctor_required": "Введіть ім'я та спеціалізацію.",
        "flash_slot_added": "Слот додано.",
        "flash_datetime_invalid": "Невірний формат дати. Використайте YYYY-MM-DD HH:MM.",
        "flash_slot_required": "Оберіть лікаря і час.",
        "flash_news_added": "Новину опубліковано.",
        "flash_news_required": "Заповніть заголовок і текст.",
    },
    "de": {
        "site_name": "Tierklinik",
        "nav_home": "Startseite",
        "nav_appointments": "Termin",
        "nav_news": "News",
        "nav_admin": "Admin",
        "nav_menu": "Menu",
        "nav_register": "Registrierung",
        "nav_logout": "Abmelden",
        "nav_profile": "Profil",
        "news_back": "Zuruck zu den News",
        "profile_title": "Mein Profil",
        "profile_subtitle": "Fugen Sie ein Haustier hinzu und sehen Sie Ihre Termine.",
        "profile_contact": "Meine Daten",
        "profile_full_name": "Vor- und Nachname",
        "profile_phone": "Telefon",
        "profile_email": "E-Mail",
        "profile_save": "Daten speichern",
        "profile_pets": "Meine Haustiere",
        "profile_add_pet": "Haustier hinzufugen",
        "profile_pet_name": "Name des Tieres",
        "profile_pet_species": "Tierart",
        "profile_pet_birth": "Geburtsdatum",
        "profile_pet_save": "Speichern",
        "profile_no_pets": "Noch keine Haustiere.",
        "profile_appointments": "Meine Termine",
        "profile_no_appointments": "Noch keine Termine.",
        "species_cat": "Katze",
        "species_dog": "Hund",
        "species_bird": "Vogel",
        "species_other": "Andere",
        "admin_overview": "Ubersicht",
        "admin_doctors": "Arzte",
        "admin_slots": "Slots",
        "admin_news": "News",
        "admin_image": "Bild",
        "admin_actions": "Aktionen",
        "admin_edit": "Bearbeiten",
        "admin_delete": "Loschen",
        "admin_save": "Speichern",
        "admin_cancel": "Abbrechen",
        "admin_status": "Status",
        "admin_mark_free": "Als frei markieren",
        "admin_mark_busy": "Als belegt markieren",
        "admin_remove_image": "Bild entfernen",
        "admin_doctor_photo": "Arztfoto",
        "admin_remove_photo": "Foto entfernen",
        "admin_add_appointment": "Termin hinzufugen",
        "admin_select_client": "Kunde",
        "admin_select_pet": "Haustier",
        "admin_select_slot": "Slot",
        "admin_reason": "Grund des Besuchs",
        "flash_image_invalid": "Nur JPG-, PNG- oder WEBP-Bilder sind erlaubt.",
        "flash_doctor_deleted": "Arzt wurde geloscht.",
        "flash_doctor_updated": "Arztdaten aktualisiert.",
        "flash_slot_deleted": "Slot wurde geloscht.",
        "flash_slot_status": "Slot-Status aktualisiert.",
        "flash_news_deleted": "News wurde geloscht.",
        "flash_news_updated": "News wurde aktualisiert.",
        "flash_pet_added": "Haustier hinzugefugt.",
        "flash_pet_required": "Bitte Name und Geburtsdatum angeben.",
        "flash_pet_select": "Bitte ein Haustier auswahlen.",
        "flash_pet_updated": "Haustier aktualisiert.",
        "flash_pet_deleted": "Haustier geloscht.",
        "flash_profile_updated": "Profildaten aktualisiert.",
        "flash_profile_invalid": "Bitte Name, Telefon und E-Mail prufen.",
        "flash_appointment_deleted": "Termin wurde geloscht.",
        "flash_appointment_updated": "Termin wurde aktualisiert.",
        "flash_appointment_added": "Termin erstellt.",
        "flash_appointment_invalid": "Bitte Arzt, Kunde, Haustier und Slot auswahlen.",
        "footer_title": "Ruhige Hilfe fur Haustiere",
        "footer_text": "Wir arbeiten mit Sorgfalt, ohne Hektik und mit klarem Zeitplan.",
        "footer_phone": "+49 30 1234 5678",
        "footer_address": "Ruhige Str. 18",
        "hero_eyebrow": "Tierarztpraxis",
        "hero_title": "Termine ohne Hektik. Ein Team, dem man vertraut.",
        "hero_lead": "Bequemer Zeitplan, moderne Raume und ein ruhiger Umgang mit jedem Tier.",
        "hero_cta": "Termin buchen",
        "hero_news": "News lesen",
        "hero_card_title": "Freie Zeiten",
        "hero_card_text": "Wir zeigen freie Zeiten fur den gewahlten Arzt.",
        "hero_point_one": "Arzt wahlen",
        "hero_point_two": "Transparenter Besuchsgrund",
        "hero_point_three": "Bestatigung per E-Mail",
        "stats_years": "12 Jahre",
        "stats_years_text": "Erfahrung und festes Team",
        "stats_doctors": "3 Arzte",
        "stats_doctors_text": "Spezialisten mit Profilen",
        "stats_days": "5 Tage",
        "stats_days_text": "Aktueller Plan im Voraus",
        "news_fresh": "Aktuelle News",
        "news_all": "Alle News",
        "appointments_title": "Termin beim Arzt",
        "appointments_subtitle": "Wahlen Sie einen Spezialisten und buchen Sie einen freien Termin.",
        "appointments_doctor_label": "Arzt",
        "appointments_doctor_placeholder": "Arzt auswahlen",
        "appointments_empty": "Wahlen Sie einen Arzt, um freie Zeiten zu sehen.",
        "appointments_no_slots": "Keine freien Slots. Bitte spater versuchen.",
        "appointments_pet_placeholder": "Name des Tieres",
        "appointments_reason_placeholder": "Grund des Besuchs",
        "appointments_book": "Buchen",
        "appointments_select": "Arzt auswahlen",
        "appointments_choose_doctor": "Arzt auswahlen",
        "appointments_change_doctor": "Anderen Arzt wahlen",
        "appointments_add_pet": "Haustier hinzufugen",
        "appointments_pet_required": "Bitte Haustier auswahlen.",
        "modal_add_pet": "Haustier hinzufugen",
        "modal_save_pet": "Haustier speichern",
        "news_title": "News",
        "news_subtitle": "Alle Neuigkeiten zur Klinik und hilfreiche Hinweise.",
        "register_title": "Registrierung",
        "register_subtitle": "Wir senden einen Bestatigungscode per E-Mail.",
        "register_email": "E-Mail",
        "register_cta": "Code erhalten",
        "register_hint": "Der Code wird in der Serverkonsole im Demo-Modus angezeigt.",
        "verify_title": "E-Mail bestatigen",
        "verify_subtitle": "Der Code wurde an {email} gesendet. Er gilt 10 Minuten.",
        "verify_code": "Code",
        "verify_cta": "Bestatigen",
        "admin_login_title": "Adminbereich",
        "admin_login_subtitle": "Bitte Passwort eingeben.",
        "admin_password": "Passwort",
        "admin_login_cta": "Einloggen",
        "admin_title": "Adminbereich",
        "admin_subtitle": "Arzte, Termine und News verwalten.",
        "admin_add_doctor": "Arzt hinzufugen",
        "admin_name": "Name",
        "admin_name_placeholder": "Vor- und Nachname",
        "admin_specialty": "Fachgebiet",
        "admin_specialty_placeholder": "Therapeut",
        "admin_add": "Hinzufugen",
        "admin_add_slot": "Slot hinzufugen",
        "admin_select_doctor": "Arzt auswahlen",
        "admin_datetime": "Datum und Uhrzeit",
        "admin_datetime_placeholder": "2025-02-10 14:00",
        "admin_publish": "Veroffentlichen",
        "admin_add_news": "News veroffentlichen",
        "admin_title_label": "Titel",
        "admin_title_placeholder": "News",
        "admin_body_label": "Text",
        "admin_body_placeholder": "Kurze Ankundigung",
        "admin_upcoming_slots": "Kommende Slots",
        "admin_latest_appointments": "Letzte Termine",
        "admin_no_appointments": "Noch keine Termine.",
        "status_free": "Frei",
        "status_busy": "Belegt",
        "flash_verify_first": "Bitte zuerst die E-Mail bestatigen.",
        "flash_slot_unavailable": "Slot ist nicht mehr verfugbar. Bitte andere Zeit wahlen.",
        "flash_fill_fields": "Bitte Name des Tieres und Grund angeben.",
        "flash_booked": "Termin bestatigt. Wir erwarten Sie!",
        "flash_email_invalid": "Bitte eine gultige E-Mail eingeben.",
        "flash_code_sent": "Code wurde per E-Mail gesendet.",
        "flash_code_invalid": "Ungultiger Code. Bitte erneut versuchen.",
        "flash_code_expired": "Code ist abgelaufen. Neuen Code anfordern.",
        "flash_verified": "E-Mail bestatigt. Terminbuchung moglich.",
        "flash_admin_password": "Falsches Administrator-Passwort.",
        "flash_doctor_added": "Arzt hinzugefugt.",
        "flash_doctor_required": "Bitte Name und Fachgebiet angeben.",
        "flash_slot_added": "Slot hinzugefugt.",
        "flash_datetime_invalid": "Ungultiges Datumsformat. Nutzen Sie YYYY-MM-DD HH:MM.",
        "flash_slot_required": "Bitte Arzt und Zeit wahlen.",
        "flash_news_added": "News veroffentlicht.",
        "flash_news_required": "Bitte Titel und Text ausfullen.",
    },
}


def init_db():
    migrate_legacy_schema()
    Base.metadata.create_all(bind=engine)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    with SessionLocal() as db:
        if db.query(Doctor).count() == 0:
            doctors = [
                Doctor(name="Анна Седова", specialty="Терапевт"),
                Doctor(name="Илья Дробышев", specialty="Хирург"),
                Doctor(name="Марина Осина", specialty="Дерматолог"),
            ]
            db.add_all(doctors)
            db.commit()

        if db.query(News).count() == 0:
            db.add_all(
                [
                    News(
                        title="Новый кабинет УЗИ",
                        body="С этой недели работает тихий кабинет УЗИ. Запись доступна по будням.",
                    ),
                    News(
                        title="Акция на вакцинацию",
                        body="Скидка 15% на комплексную вакцинацию кошек и собак до конца месяца.",
                    ),
                ]
            )
            db.commit()

        if db.query(Slot).count() == 0:
            doctors = db.query(Doctor).all()
            now = datetime.now().replace(minute=0, second=0, microsecond=0)
            slots = []
            for doctor in doctors:
                for day in range(0, 5):
                    day_start = now + timedelta(days=day)
                    for hour in (10, 12, 15):
                        slots.append(
                            Slot(
                                doctor_id=doctor.id,
                                start_time=day_start.replace(hour=hour),
                            )
                        )
            db.add_all(slots)
            db.commit()


def migrate_legacy_schema():
    if not os.path.exists("example.db"):
        return

    connection = sqlite3.connect("example.db")
    cursor = connection.cursor()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
    )
    if not cursor.fetchone():
        connection.close()
        return

    cursor.execute("PRAGMA table_info(users)")
    columns = {row[1] for row in cursor.fetchall()}
    updates = []

    if "username" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN username TEXT")
        updates.append("username")
    if "email" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
        updates.append("email")
    if "is_verified" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN is_verified INTEGER DEFAULT 0")
        updates.append("is_verified")
    if "created_at" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
        updates.append("created_at")
    if "full_name" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
    if "phone" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT")

    if updates:
        cursor.execute(
            "UPDATE users SET username = COALESCE(username, email), "
            "email = COALESCE(email, username), "
            "is_verified = COALESCE(is_verified, 0), "
            "created_at = COALESCE(created_at, ?)",
            (datetime.utcnow().isoformat(),),
        )

    connection.commit()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='news'"
    )
    if cursor.fetchone():
        cursor.execute("PRAGMA table_info(news)")
        news_columns = {row[1] for row in cursor.fetchall()}
        if "image_path" not in news_columns:
            cursor.execute("ALTER TABLE news ADD COLUMN image_path TEXT")
            connection.commit()

    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='doctors'"
    )
    if cursor.fetchone():
        cursor.execute("PRAGMA table_info(doctors)")
        doctor_columns = {row[1] for row in cursor.fetchall()}
        if "photo_path" not in doctor_columns:
            cursor.execute("ALTER TABLE doctors ADD COLUMN photo_path TEXT")
            connection.commit()

    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='pets'"
    )
    if cursor.fetchone():
        cursor.execute("PRAGMA table_info(pets)")
        pet_columns = {row[1] for row in cursor.fetchall()}
        if "species" not in pet_columns:
            cursor.execute("ALTER TABLE pets ADD COLUMN species TEXT")
            cursor.execute(
                "UPDATE pets SET species = COALESCE(species, ?)",
                ("other",),
            )
            connection.commit()

    connection.close()


init_db()


def generate_code():
    return "".join(random.choices(string.digits, k=6))


def send_code(email, code):
    print(f"[AUTH] Код для {email}: {code}")


def allowed_image(filename):
    allowed = {"jpg", "jpeg", "png", "webp"}
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


def remove_uploaded_image(image_path):
    if not image_path:
        return
    if image_path.startswith("uploads/"):
        full_path = os.path.join("static", image_path)
        if os.path.exists(full_path):
            os.remove(full_path)


def save_uploaded_image(image):
    if not image or not image.filename:
        return None
    filename = secure_filename(image.filename)
    if not allowed_image(filename):
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    image_path = os.path.join("uploads", unique_name)
    image.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
    return image_path


def get_language():
    lang = session.get("lang", "uk")
    if lang not in SUPPORTED_LANGUAGES:
        return "uk"
    return lang


def translate(key, **kwargs):
    lang = get_language()
    text = TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS["uk"].get(key, key)
    if kwargs:
        return text.format(**kwargs)
    return text


def language_url(target_lang):
    if request.endpoint:
        params = request.args.to_dict(flat=True)
        params["lang"] = target_lang
        return url_for(request.endpoint, **(request.view_args or {}), **params)
    return f"{request.path}?lang={target_lang}"


def get_current_user(db):
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.query(User).get(user_id)


def get_species_options():
    return [
        ("cat", translate("species_cat")),
        ("dog", translate("species_dog")),
        ("bird", translate("species_bird")),
        ("other", translate("species_other")),
    ]


def parse_date(value):
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError("Invalid date format")


def require_admin():
    return session.get("is_admin")


@app.before_request
def apply_language():
    requested = request.args.get("lang")
    if requested in SUPPORTED_LANGUAGES:
        session["lang"] = requested


@app.context_processor
def inject_globals():
    return {
        "t": translate,
        "current_lang": get_language(),
        "languages": SUPPORTED_LANGUAGES,
        "lang_url": language_url,
    }


@app.route("/")
def home():
    with SessionLocal() as db:
        news = db.query(News).order_by(News.created_at.desc()).limit(3).all()
    return render_template("home.html", news=news)


@app.route("/news")
def news():
    with SessionLocal() as db:
        all_news = db.query(News).order_by(News.created_at.desc()).all()
    return render_template("news.html", news=all_news)


@app.route("/news/<int:news_id>")
def news_detail(news_id):
    with SessionLocal() as db:
        item = db.query(News).filter(News.id == news_id).first()
    if not item:
        return redirect(url_for("news"))
    return render_template("news_detail.html", item=item)


@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    with SessionLocal() as db:
        doctors = db.query(Doctor).all()
        selected_id = request.args.get("doctor_id", type=int)
        selected_doctor = None
        available_slots = []
        slots_by_day = []
        pets = []

        if selected_id:
            selected_doctor = db.query(Doctor).get(selected_id)
            if selected_doctor:
                available_slots = (
                    db.query(Slot)
                    .filter(
                        Slot.doctor_id == selected_id,
                        Slot.is_booked == False,
                        Slot.start_time >= datetime.now(),
                    )
                    .order_by(Slot.start_time.asc())
                    .all()
                )
                grouped = {}
                for slot in available_slots:
                    day_key = slot.start_time.date()
                    grouped.setdefault(day_key, []).append(slot)
                slots_by_day = sorted(grouped.items(), key=lambda item: item[0])

        if session.get("user_id"):
            pets = (
                db.query(Pet)
                .filter(Pet.user_id == session["user_id"])
                .order_by(Pet.name.asc())
                .all()
            )

        if request.method == "POST":
            if not session.get("user_id"):
                flash(translate("flash_verify_first"), "warning")
                return redirect(url_for("register", next=request.full_path))

            slot_id = request.form.get("slot_id", type=int)
            pet_id = request.form.get("pet_id", type=int)
            reason = request.form.get("reason", "").strip()
            slot = db.query(Slot).get(slot_id)
            pet = None
            if pet_id:
                pet = (
                    db.query(Pet)
                    .filter(Pet.id == pet_id, Pet.user_id == session["user_id"])
                    .first()
                )
            if not pet:
                flash(translate("flash_pet_select"), "error")
                return redirect(url_for("appointments", doctor_id=selected_id))

            if not slot or slot.is_booked:
                flash(translate("flash_slot_unavailable"), "error")
            elif not reason:
                flash(translate("flash_fill_fields"), "error")
            else:
                appointment = Appointment(
                    user_id=session["user_id"],
                    slot_id=slot.id,
                    pet_name=pet.name,
                    reason=reason,
                )
                slot.is_booked = True
                db.add(appointment)
                db.commit()
                flash(translate("flash_booked"), "success")
                return redirect(url_for("appointments", doctor_id=slot.doctor_id))

        return render_template(
            "appointments.html",
            doctors=doctors,
            selected_doctor=selected_doctor,
            available_slots=available_slots,
            pets=pets,
            species_options=get_species_options(),
            slots_by_day=slots_by_day,
        )


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not session.get("user_id"):
        return redirect(url_for("register", next=request.full_path))

    with SessionLocal() as db:
        user = db.query(User).get(session["user_id"])

        if request.method == "POST":
            action = request.form.get("action")
            if action == "update_profile":
                full_name = request.form.get("full_name", "").strip()
                phone = request.form.get("phone", "").strip()
                email = request.form.get("email", "").strip().lower()
                if full_name and email and "@" in email:
                    existing = (
                        db.query(User)
                        .filter(User.email == email, User.id != user.id)
                        .first()
                    )
                    if existing:
                        flash(translate("flash_profile_invalid"), "error")
                    else:
                        user.full_name = full_name
                        user.phone = phone
                        user.email = email
                        user.username = email
                        db.commit()
                        session["user_email"] = user.email
                        flash(translate("flash_profile_updated"), "success")
                        return redirect(url_for("profile"))
                else:
                    flash(translate("flash_profile_invalid"), "error")
            elif action == "add_pet":
                pet_name = request.form.get("pet_name", "").strip()
                pet_birth = request.form.get("pet_birth", "").strip()
                pet_species = request.form.get("pet_species", "").strip()
                if pet_name and pet_birth and pet_species:
                    try:
                        birth_date = parse_date(pet_birth)
                        db.add(
                            Pet(
                                user_id=user.id,
                                name=pet_name,
                                species=pet_species,
                                birth_date=birth_date,
                            )
                        )
                        db.commit()
                        flash(translate("flash_pet_added"), "success")
                        return redirect(url_for("profile"))
                    except ValueError:
                        flash(translate("flash_pet_required"), "error")
                else:
                    flash(translate("flash_pet_required"), "error")

        pets = (
            db.query(Pet)
            .filter(Pet.user_id == user.id)
            .order_by(Pet.name.asc())
            .all()
        )
        appointments = (
            db.query(Appointment)
            .options(joinedload(Appointment.slot).joinedload(Slot.doctor))
            .filter(Appointment.user_id == user.id)
            .order_by(Appointment.created_at.desc())
            .all()
        )

    return render_template(
        "profile.html",
        user=user,
        pets=pets,
        appointments=appointments,
        species_options=get_species_options(),
        species_map=dict(get_species_options()),
    )


@app.route("/profile/pets/<int:pet_id>", methods=["GET", "POST"])
def profile_pet_edit(pet_id):
    if not session.get("user_id"):
        return redirect(url_for("register", next=request.full_path))

    with SessionLocal() as db:
        pet = (
            db.query(Pet)
            .filter(Pet.id == pet_id, Pet.user_id == session["user_id"])
            .first()
        )
        if not pet:
            return redirect(url_for("profile"))

        if request.method == "POST":
            action = request.form.get("action")
            if action == "delete":
                db.delete(pet)
                db.commit()
                flash(translate("flash_pet_deleted"), "success")
                return redirect(url_for("profile"))

            pet_name = request.form.get("pet_name", "").strip()
            pet_birth = request.form.get("pet_birth", "").strip()
            pet_species = request.form.get("pet_species", "").strip()
            if pet_name and pet_birth and pet_species:
                try:
                    pet.birth_date = parse_date(pet_birth)
                    pet.name = pet_name
                    pet.species = pet_species
                    db.commit()
                    flash(translate("flash_pet_updated"), "success")
                    return redirect(url_for("profile"))
                except ValueError:
                    flash(translate("flash_pet_required"), "error")
            else:
                flash(translate("flash_pet_required"), "error")

    return render_template(
        "profile_pet_edit.html",
        pet=pet,
        species_options=get_species_options(),
    )


@app.route("/pets/create", methods=["POST"])
def pets_create():
    if not session.get("user_id"):
        return jsonify({"error": translate("flash_verify_first")}), 401

    data = request.get_json(silent=True) or {}
    pet_name = str(data.get("name", "")).strip()
    pet_birth = str(data.get("birth_date", "")).strip()
    pet_species = str(data.get("species", "")).strip()

    if not pet_name or not pet_birth or not pet_species:
        return jsonify({"error": translate("flash_pet_required")}), 400

    try:
        birth_date = datetime.strptime(pet_birth, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": translate("flash_pet_required")}), 400

    with SessionLocal() as db:
        pet = Pet(
            user_id=session["user_id"],
            name=pet_name,
            species=pet_species,
            birth_date=birth_date,
        )
        db.add(pet)
        db.commit()
        db.refresh(pet)

    return jsonify(
        {
            "id": pet.id,
            "name": pet.name,
            "species": pet.species,
            "birth_date": pet.birth_date.strftime("%Y-%m-%d"),
        }
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not email or "@" not in email:
            flash(translate("flash_email_invalid"), "error")
            return redirect(url_for("register"))

        code = generate_code()
        expires_at = datetime.utcnow() + timedelta(minutes=10)

        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(email=email, username=email, is_verified=False)
                db.add(user)
                db.commit()
            elif not user.username:
                user.username = email
                db.commit()

            db.query(VerificationCode).filter(VerificationCode.email == email).delete()
            db.add(VerificationCode(email=email, code=code, expires_at=expires_at))
            db.commit()

        session["pending_email"] = email
        send_code(email, code)
        flash(translate("flash_code_sent"), "success")
        next_url = request.args.get("next")
        return redirect(url_for("verify", next=next_url))

    return render_template("register.html")


@app.route("/verify", methods=["GET", "POST"])
def verify():
    pending_email = session.get("pending_email")
    if not pending_email:
        return redirect(url_for("register"))

    if request.method == "POST":
        code = request.form.get("code", "").strip()
        with SessionLocal() as db:
            record = (
                db.query(VerificationCode)
                .filter(VerificationCode.email == pending_email)
                .first()
            )
            if not record or record.code != code:
                flash(translate("flash_code_invalid"), "error")
            elif record.expires_at < datetime.utcnow():
                flash(translate("flash_code_expired"), "error")
                db.delete(record)
                db.commit()
            else:
                user = db.query(User).filter(User.email == pending_email).first()
                user.is_verified = True
                db.delete(record)
                db.commit()
                session.pop("pending_email", None)
                session["user_id"] = user.id
                session["user_email"] = user.email
                flash(translate("flash_verified"), "success")
                next_url = request.args.get("next")
                return redirect(next_url or url_for("appointments"))

    return render_template("verify.html", email=pending_email)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == os.environ.get("ADMIN_PASSWORD", "admin123"):
            session["is_admin"] = True
            return redirect(url_for("admin"))
        flash(translate("flash_admin_password"), "error")
    return render_template("admin_login.html")


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add_appointment":
                doctor_id = request.form.get("doctor_id", type=int)
                user_id = request.form.get("user_id", type=int)
                pet_id = request.form.get("pet_id", type=int)
                slot_id = request.form.get("slot_id", type=int)
                reason = request.form.get("reason", "").strip()

                if not (doctor_id and user_id and pet_id and slot_id and reason):
                    flash(translate("flash_appointment_invalid"), "error")
                    return redirect(url_for("admin"))

                slot = (
                    db.query(Slot)
                    .filter(Slot.id == slot_id, Slot.doctor_id == doctor_id)
                    .first()
                )
                pet = (
                    db.query(Pet)
                    .filter(Pet.id == pet_id, Pet.user_id == user_id)
                    .first()
                )
                if not slot or slot.is_booked or not pet:
                    flash(translate("flash_appointment_invalid"), "error")
                    return redirect(url_for("admin"))

                appointment = Appointment(
                    user_id=user_id,
                    slot_id=slot.id,
                    pet_name=pet.name,
                    reason=reason,
                )
                slot.is_booked = True
                db.add(appointment)
                db.commit()
                flash(translate("flash_appointment_added"), "success")
                return redirect(url_for("admin"))
            if action == "delete_appointment":
                appointment_id = request.form.get("appointment_id", type=int)
                appointment = db.query(Appointment).get(appointment_id)
                if appointment:
                    slot = db.query(Slot).get(appointment.slot_id)
                    if slot:
                        slot.is_booked = False
                    db.delete(appointment)
                    db.commit()
                    flash(translate("flash_appointment_deleted"), "success")
                    return redirect(url_for("admin"))

        upcoming_slots = (
            db.query(Slot)
            .options(joinedload(Slot.doctor))
            .filter(Slot.start_time >= datetime.now())
            .order_by(Slot.start_time.asc())
            .limit(12)
            .all()
        )
        appointments = (
            db.query(Appointment)
            .options(joinedload(Appointment.slot).joinedload(Slot.doctor))
            .order_by(Appointment.created_at.desc())
            .limit(10)
            .all()
        )
        doctors = db.query(Doctor).order_by(Doctor.name.asc()).all()
        users = db.query(User).order_by(User.email.asc()).all()
        pets = db.query(Pet).order_by(Pet.name.asc()).all()
        available_slots = (
            db.query(Slot)
            .options(joinedload(Slot.doctor))
            .filter(Slot.is_booked == False, Slot.start_time >= datetime.now())
            .order_by(Slot.start_time.asc())
            .limit(50)
            .all()
        )

    return render_template(
        "admin.html",
        upcoming_slots=upcoming_slots,
        appointments=appointments,
        doctors=doctors,
        users=users,
        pets=pets,
        available_slots=available_slots,
    )


@app.route("/admin/appointments/<int:appointment_id>", methods=["GET", "POST"])
def admin_appointment_edit(appointment_id):
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        appointment = (
            db.query(Appointment)
            .options(joinedload(Appointment.slot).joinedload(Slot.doctor))
            .filter(Appointment.id == appointment_id)
            .first()
        )
        if not appointment:
            return redirect(url_for("admin"))

        if request.method == "POST":
            pet_name = request.form.get("pet_name", "").strip()
            reason = request.form.get("reason", "").strip()
            if pet_name and reason:
                appointment.pet_name = pet_name
                appointment.reason = reason
                db.commit()
                flash(translate("flash_appointment_updated"), "success")
                return redirect(url_for("admin"))
            flash(translate("flash_fill_fields"), "error")

    return render_template("admin_appointment_edit.html", appointment=appointment)


@app.route("/admin/doctors", methods=["GET", "POST"])
def admin_doctors():
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add":
                name = request.form.get("name", "").strip()
                specialty = request.form.get("specialty", "").strip()
                image = request.files.get("photo")
                photo_path = None
                if image and image.filename:
                    photo_path = save_uploaded_image(image)
                    if not photo_path:
                        flash(translate("flash_image_invalid"), "error")
                        return redirect(url_for("admin_doctors"))
                if name and specialty:
                    db.add(Doctor(name=name, specialty=specialty, photo_path=photo_path))
                    db.commit()
                    flash(translate("flash_doctor_added"), "success")
                    return redirect(url_for("admin_doctors"))
                flash(translate("flash_doctor_required"), "error")
            elif action == "delete":
                doctor_id = request.form.get("doctor_id", type=int)
                doctor = db.query(Doctor).get(doctor_id)
                if doctor:
                    if doctor.photo_path:
                        remove_uploaded_image(doctor.photo_path)
                    slot_ids = [
                        slot.id
                        for slot in db.query(Slot.id).filter(Slot.doctor_id == doctor.id).all()
                    ]
                    if slot_ids:
                        db.query(Appointment).filter(Appointment.slot_id.in_(slot_ids)).delete(
                            synchronize_session=False
                        )
                        db.query(Slot).filter(Slot.id.in_(slot_ids)).delete(
                            synchronize_session=False
                        )
                    db.delete(doctor)
                    db.commit()
                    flash(translate("flash_doctor_deleted"), "success")
                    return redirect(url_for("admin_doctors"))

        doctors = db.query(Doctor).order_by(Doctor.name.asc()).all()

    return render_template("admin_doctors.html", doctors=doctors)


@app.route("/admin/doctors/<int:doctor_id>", methods=["GET", "POST"])
def admin_doctor_edit(doctor_id):
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        doctor = db.query(Doctor).get(doctor_id)
        if not doctor:
            return redirect(url_for("admin_doctors"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            specialty = request.form.get("specialty", "").strip()
            remove_photo = request.form.get("remove_photo") == "1"
            image = request.files.get("photo")
            if name and specialty:
                doctor.name = name
                doctor.specialty = specialty
                if remove_photo and doctor.photo_path:
                    remove_uploaded_image(doctor.photo_path)
                    doctor.photo_path = None
                if image and image.filename:
                    new_path = save_uploaded_image(image)
                    if not new_path:
                        flash(translate("flash_image_invalid"), "error")
                        return redirect(url_for("admin_doctor_edit", doctor_id=doctor.id))
                    if doctor.photo_path:
                        remove_uploaded_image(doctor.photo_path)
                    doctor.photo_path = new_path
                db.commit()
                flash(translate("flash_doctor_updated"), "success")
                return redirect(url_for("admin_doctors"))
            flash(translate("flash_doctor_required"), "error")

    return render_template("admin_doctor_edit.html", doctor=doctor)


@app.route("/admin/slots", methods=["GET", "POST"])
def admin_slots():
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add":
                doctor_id = request.form.get("doctor_id", type=int)
                start_time = request.form.get("start_time", "").strip()
                if doctor_id and start_time:
                    try:
                        parsed_time = datetime.strptime(start_time, "%Y-%m-%d %H:%M")
                        db.add(Slot(doctor_id=doctor_id, start_time=parsed_time))
                        db.commit()
                        flash(translate("flash_slot_added"), "success")
                        return redirect(url_for("admin_slots"))
                    except ValueError:
                        flash(translate("flash_datetime_invalid"), "error")
                else:
                    flash(translate("flash_slot_required"), "error")
            elif action == "toggle":
                slot_id = request.form.get("slot_id", type=int)
                slot = db.query(Slot).get(slot_id)
                if slot:
                    if slot.is_booked and slot.appointment:
                        db.delete(slot.appointment)
                    slot.is_booked = not slot.is_booked
                    db.commit()
                    flash(translate("flash_slot_status"), "success")
                    return redirect(url_for("admin_slots"))
            elif action == "delete":
                slot_id = request.form.get("slot_id", type=int)
                slot = db.query(Slot).get(slot_id)
                if slot:
                    if slot.appointment:
                        db.delete(slot.appointment)
                    db.delete(slot)
                    db.commit()
                    flash(translate("flash_slot_deleted"), "success")
                    return redirect(url_for("admin_slots"))

        doctors = db.query(Doctor).all()
        slots = (
            db.query(Slot)
            .options(joinedload(Slot.doctor))
            .filter(Slot.start_time >= datetime.now())
            .order_by(Slot.start_time.asc())
            .limit(20)
            .all()
        )

    return render_template(
        "admin_slots.html",
        doctors=doctors,
        slots=slots,
    )


@app.route("/admin/news", methods=["GET", "POST"])
def admin_news():
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "add":
                title = request.form.get("title", "").strip()
                body = request.form.get("body", "").strip()
                image = request.files.get("image")
                image_path = None

                if image and image.filename:
                    filename = secure_filename(image.filename)
                    if allowed_image(filename):
                        ext = filename.rsplit(".", 1)[1].lower()
                        unique_name = f"{uuid.uuid4().hex}.{ext}"
                        image_path = os.path.join("uploads", unique_name)
                        image.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
                    else:
                        flash(translate("flash_image_invalid"), "error")
                        return redirect(url_for("admin_news"))

                if title and body:
                    db.add(News(title=title, body=body, image_path=image_path))
                    db.commit()
                    flash(translate("flash_news_added"), "success")
                    return redirect(url_for("admin_news"))
                flash(translate("flash_news_required"), "error")
            elif action == "delete":
                news_id = request.form.get("news_id", type=int)
                item = db.query(News).get(news_id)
                if item:
                    remove_uploaded_image(item.image_path)
                    db.delete(item)
                    db.commit()
                    flash(translate("flash_news_deleted"), "success")
                    return redirect(url_for("admin_news"))

        all_news = db.query(News).order_by(News.created_at.desc()).all()

    return render_template("admin_news.html", news=all_news)


@app.route("/admin/news/<int:news_id>", methods=["GET", "POST"])
def admin_news_edit(news_id):
    if not require_admin():
        return redirect(url_for("admin_login"))

    with SessionLocal() as db:
        item = db.query(News).get(news_id)
        if not item:
            return redirect(url_for("admin_news"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            remove_image = request.form.get("remove_image") == "1"
            image = request.files.get("image")

            if remove_image and item.image_path:
                remove_uploaded_image(item.image_path)
                item.image_path = None

            if image and image.filename:
                filename = secure_filename(image.filename)
                if allowed_image(filename):
                    if item.image_path:
                        remove_uploaded_image(item.image_path)
                    ext = filename.rsplit(".", 1)[1].lower()
                    unique_name = f"{uuid.uuid4().hex}.{ext}"
                    item.image_path = os.path.join("uploads", unique_name)
                    image.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_name))
                else:
                    flash(translate("flash_image_invalid"), "error")
                    return redirect(url_for("admin_news_edit", news_id=news_id))

            if title and body:
                item.title = title
                item.body = body
                db.commit()
                flash(translate("flash_news_updated"), "success")
                return redirect(url_for("admin_news"))
            flash(translate("flash_news_required"), "error")

    return render_template("admin_news_edit.html", item=item)


if __name__ == "__main__":
    app.run(debug=True)
