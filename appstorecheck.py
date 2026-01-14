import streamlit as st
import requests
import csv
import json
import re
import time
import os

# -------------------------------
# Извлечение app_id из ссылки
# -------------------------------
def extract_app_id(app_url):
    match = re.search(r'/id(\d+)', app_url)
    if not match:
        raise ValueError("Не удалось извлечь app_id из ссылки.")
    return match.group(1)

# -------------------------------
# Загрузка отзывов
# -------------------------------
def fetch_reviews(app_id, region, output_file, status_callback=None):
    region = region.upper()

    base_url = (
        f"https://itunes.apple.com/{region}/rss/customerreviews/"
        f"id={app_id}/page={{}}/sortby=mostrecent/json"
    )

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json"
    }

    all_reviews = []
    page = 1

    while True:
        url = base_url.format(page)

        if status_callback:
            status_callback(f"Загружается страница {page}...")

        try:
            response = requests.get(url, headers=headers, timeout=15)

            if response.status_code == 400:
                return None, (
                    f"Apple API вернул 400. "
                    f"Регион '{region}' может не поддерживать отзывы для этого приложения."
                )

            response.raise_for_status()

        except requests.exceptions.RequestException as e:
            return None, f"Ошибка сети: {e}"

        try:
            data = response.json()
        except json.JSONDecodeError:
            return None, "Ошибка разбора JSON."

        entries = data.get("feed", {}).get("entry", [])

        if not entries or len(entries) <= 1:
            break

        for entry in entries[1:]:
            review = {
                "username": entry["author"]["name"]["label"],
                "rating": entry["im:rating"]["label"],
                "review_text": entry["content"]["label"],
                "date": entry["updated"]["label"],
                "app_version": entry.get("im:version", {}).get("label", "")
            }
            all_reviews.append(review)

        page += 1
        time.sleep(1)

    if not all_reviews:
        return None, "Отзывы не найдены. Возможно, Apple не предоставляет их для этого региона."

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["username", "rating", "review_text", "date", "app_version"]
        )
        writer.writeheader()
        writer.writerows(all_reviews)

    return all_reviews, None



# -------------------------------
# STREAMLIT UI
# -------------------------------
st.set_page_config(page_title="App Store Reviews Scraper", layout="centered")

st.title("📱 App Store Review Scraper")
st.write("Сбор отзывов из Apple App Store и сохранение в CSV")

app_url = st.text_input("Ссылка на приложение в App Store")
region = st.text_input("Регион (us, ru, de и т.д.)", value="us")

if st.button("Собрать отзывы"):
    if not app_url or not region:
        st.error("Пожалуйста, заполните все поля.")
    else:
        try:
            app_id = extract_app_id(app_url)
            output_file = f"app_reviews_{app_id}_{region}.csv"

            status = st.empty()
            progress = st.spinner("Загрузка отзывов...")

            with progress:
                reviews, error = fetch_reviews(
                    app_id,
                    region.lower(),
                    output_file,
                    status_callback=status.text
                )

            if error:
                st.error(error)
            else:
                st.success(f"Готово! Загружено отзывов: {len(reviews)}")

                with open(output_file, "rb") as f:
                    st.download_button(
                        label="⬇️ Скачать CSV",
                        data=f,
                        file_name=output_file,
                        mime="text/csv"
                    )

        except Exception as e:
            st.error(f"Ошибка: {e}")
