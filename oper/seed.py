"""Synthetic tickets for a software support desk. No real user data."""
from time import time

TEAM = [
    (1, "Aida Tokto", 2, 1, ("en", "ky")),
    (2, "Deniz Kaya", 2, 1, ("en", "tr")),
    (3, "Timur Ali", 3, 1, ("kk", "ru")),
    (4, "Selin Aras", 2, 1, ("tr",)),
    (5, "Kamila Bek", 2, 0, ("ky", "ru")),
]

# Customer, subject, message, language, priority, age in minutes, agent, resolution
CASES = [
    ("Ali S.", "Weekly digest", "Haftalık özeti nasıl açabilirim?",
     "tr", "normal", 244, 4, "Shared the email preferences guide."),
    ("Nina P.", "Plan comparison", "Чем отличаются тарифы для команд?",
     "ru", "normal", 182, 3, "Sent the current feature matrix."),
    ("Sofia R.", "Renaming a workspace", "Can we rename a workspace without changing its link?",
     "en", "normal", 82, 1, None),
    ("Emre Y.", "Notification settings", "Bildirimleri yalnızca hafta içi almak istiyorum.",
     "tr", "low", 68, 2, None),
    ("Әлия С.", "Monthly report", "Өткен айдың есебін қалай жүктей аламын?",
     "kk", "normal", 53, 3, None),
    ("Seda A.", "Updating our team logo", "Yeni logoyu yükledim ama hâlâ eskisi görünüyor.",
     "tr", "low", 47, 4, None),
    ("Jamie C.", "Team locked out of workspace", "Everyone on my team sees a blank screen after signing in.",
     "en", "urgent", 32, None, None),
    ("Айбек Т.", "Invite link expired", "Командага кошулуу үчүн келген шилтеме ачылбай жатат. Жаңы шилтеме жибере аласызбы?",
     "ky", "urgent", 24, None, None),
    ("Özge D.", "Missing project files", "Dün yüklediğim dosyaları bugün projemde göremiyorum.",
     "tr", "normal", 42, None, None),
    ("Дана Б.", "Unable to export a report", "Есепті PDF форматында сақтай алмай жатырмын. Не істеуім керек?",
     "kk", "normal", 31, None, None),
    ("Илья М.", "Calendar sync delayed", "Встречи из общего календаря появляются с задержкой. Это можно исправить?",
     "ru", "normal", 18, None, None),
    ("Арууке Ж.", "Change interface language", "Тиркеменин тилин кыргызчага кантип өзгөртөм?",
     "ky", "normal", 9, None, None),
    ("Никита О.", "Custom dashboard colors", "Можно ли поменять цвет графиков в отчётах?",
     "ru", "low", 6, None, None),
]


def seed(db):
    now = int(time())
    for agent, name, capacity, online, languages in TEAM:
        db.execute("INSERT INTO agents VALUES (?,?,?,?)", (agent, name, capacity, online))
        db.executemany("INSERT INTO skills VALUES (?,?)", [(agent, lang) for lang in languages])
    for key, case in enumerate(CASES, start=1041):
        customer, subject, message, lang, priority, age, agent, note = case
        created = now - 60 * age
        assigned = created + 180 if agent else None
        resolved = created + 900 if note else None
        db.execute(
            """INSERT INTO tickets
               (id, customer, subject, message, language, priority, created,
                agent_id, assigned, resolved, resolution) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (key, customer, subject, message, lang, priority, created, agent, assigned, resolved, note),
        )
