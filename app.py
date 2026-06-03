import streamlit as st
from PIL import Image
import pytesseract
import imagehash
import sqlite3
import re

DB_NAME = "bankak_checks.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT UNIQUE,
            amount TEXT,
            date_time TEXT,
            from_account TEXT,
            to_account TEXT,
            image_hash TEXT,
            ocr_text TEXT
        )
    """)
    conn.commit()
    conn.close()

def extract_data(text):
    transaction_id = None
    amount = None
    date_time = None

    transaction_match = re.search(r"\b\d{10,14}\b", text)
    if transaction_match:
        transaction_id = transaction_match.group()

    amount_match = re.search(r"\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2}", text)
    if amount_match:
        amount = amount_match.group()

    date_match = re.search(r"\d{2}-[A-Za-z]{3}-\d{4}\s\d{2}:\d{2}:\d{2}", text)
    if date_match:
        date_time = date_match.group()

    accounts = re.findall(r"(?:\d{4}\s*){3,4}\d{1,4}", text)

    from_account = accounts[0] if len(accounts) > 0 else None
    to_account = accounts[1] if len(accounts) > 1 else None

    return transaction_id, amount, date_time, from_account, to_account

def check_transaction(transaction_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        SELECT amount, date_time, from_account, to_account
        FROM transactions
        WHERE transaction_id = ?
    """, (transaction_id,))
    result = c.fetchone()
    conn.close()
    return result

def save_transaction(transaction_id, amount, date_time, from_account, to_account, image_hash, text):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT OR IGNORE INTO transactions
        (transaction_id, amount, date_time, from_account, to_account, image_hash, ocr_text)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (transaction_id, amount, date_time, from_account, to_account, image_hash, text))
    conn.commit()
    conn.close()

init_db()

st.title("Bankak Checker")

uploaded_file = st.file_uploader(
    "ارفع صورة إشعار بنكك",
    type=["png", "jpg", "jpeg"]
)

if uploaded_file:
    image = Image.open(uploaded_file)
    st.image(image, caption="الصورة المرفوعة")

    image_hash = str(imagehash.phash(image))

    text = pytesseract.image_to_string(
        image,
        lang="ara+eng",
        config="--psm 6"
    )

    transaction_id, amount, date_time, from_account, to_account = extract_data(text)

    st.subheader("البيانات المستخرجة")

    st.write("رقم العملية:", transaction_id)

    if amount is None:
        amount = st.text_input("اكتب المبلغ يدويًا")
    else:
        st.write("المبلغ:", amount)

    st.write("التاريخ والزمن:", date_time)
    st.write("من حساب:", from_account)
    st.write("إلى حساب:", to_account)

    st.subheader("نتيجة الفحص")

    if not transaction_id:
        st.warning("⚠️ لم يتم العثور على رقم العملية")
    elif amount == "":
        st.warning("⚠️ اكتب المبلغ أولاً")
    else:
        old = check_transaction(transaction_id)

        if old:
            old_amount, old_date_time, old_from, old_to = old

            if amount != old_amount:
                st.error("❌ رقم العملية موجود سابقًا لكن المبلغ مختلف — احتمال تعديل")
                st.write("المبلغ القديم:", old_amount)
                st.write("المبلغ الجديد:", amount)
            else:
                st.error("❌ هذا الإشعار مكرر — رقم العملية مستخدم من قبل")
        else:
            st.success("✅ إشعار جديد — لم يتم العثور على رقم العملية سابقًا")
            save_transaction(
                transaction_id,
                amount,
                date_time,
                from_account,
                to_account,
                image_hash,
                text
            )

    st.subheader("النص المستخرج")
    st.text(text)