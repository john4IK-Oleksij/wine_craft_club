# 🍷 WINE VAULT — Artisan Wine Marketplace & Sommelier Club

Комерційний онлайн-маркетплейс крафтового виноробства та винний клуб, побудований на **Django**, **Django REST Framework (SimpleJWT)**, **PostgreSQL** та **ReportLab Platypus**.

---

## ✨ Основний функціонал

- **Рольова модель (RBAC):** Покупець, Сомельє / Винороб, Головний Сомельє (Метр / Куратор), Технічний Адміністратор, Суперадміністратор.
- **Вітрина та Льох сомельє:** публічні URL на базі `slug-uuid` (захист від IDOR/scraping), автоматична оптимізація зображень, рейтинг сомельє та експертна оцінка Метра (1–100).
- **Експертний блог «А чи ви знали?..»:** публікація статей Метром із крос-прив'язкою рекомендованих вінтажів.
- **Модерація та комунікація:**
  - прямі консультації «Покупець ➔ Сомельє» із системою сповіщень у шапці та кабінеті;
  - призупинення/відновлення ліцензії сомельє в 1 клік, апеляції до Метра з вкладками «Активні» / «Історія».
- **Кошик, Checkout та Склад:**
  - заборона покупки власних лотів, часткове оформлення доступних позицій, захист від перепродажу через `SELECT FOR UPDATE` та атомарне списання `F("stock") - quantity`;
  - вибір способу доставки (Нова Пошта: відділення / поштомат, кур'єр, самовивіз), історія замовлень із розгортанням у деталі прямо в особистому кабінеті.
- **PDF «Винний паспорт замовлення»:** динамічна генерація у пам'яті (`io.BytesIO` + ReportLab Platypus) із таблицею вінтажів, нотатками та рекомендаціями температури подачі.
- **Транзакційна пошта:** підтримка **Brevo HTTPS API** (для Railway) та **Gmail SMTP** із повторними спробами (retry) та PDF-вкладеннями.
- **REST API (`/api/v1/`):** JWT-автентифікація (`access`/`refresh` + blacklist), BOLA-захист замовлень, стандартизовані помилки **RFC 9457**, rate limiting.
- **Конфіденційність (GDPR):** безпечне самовидалення та анонімізація акаунта покупця зі збереженням фінансової звітності.

---

## 🛠️ Технологічний стек

- **Backend:** Python 3.11+, Django, Django REST Framework, SimpleJWT, Gunicorn, WhiteNoise
- **Database:** PostgreSQL (`dj-database-url` + `psycopg`), SQLite для локальної розробки
- **PDF:** ReportLab Platypus
- **Frontend:** Pure HTML5, BEM SCSS (`src/scss/vault.scss` ➔ `static/css/vault.css`), Vanilla JS
- **Quality & Security:** Ruff, Pylance Strict, HSTS, CSP, `X-Frame-Options: DENY`, `nosniff`

---

## ⚙️ Змінні оточення (Production / Railway)

| Змінна | Опис | Обов'язково |
| :--- | :--- | :---: |
| `SECRET_KEY` | Криптографічний ключ Django | Так |
| `DJANGO_DEBUG` | `False` для продакшену | Так (`False`) |
| `DATABASE_URL` | Рядок підключення PostgreSQL | Так |
| `EMAIL_HOST_USER` | Фірмова пошта відправника (наприклад, `winevault.club@gmail.com`) | Так |
| `BREVO_API_KEY` | API-ключ Brevo для відправки листів через HTTPS (порт 443) | Рекомендовано для Railway |
| `EMAIL_HOST_PASSWORD` | App Password Gmail (якщо використовується SMTP замість Brevo) | Опціонально |
| `ALLOWED_HOSTS` | Додаткові власні домени через кому (наприклад, `winevault.ua,www.winevault.ua`) | При підключенні свого домену |
| `CSRF_TRUSTED_ORIGINS` | Довірені HTTPS-домени через кому (наприклад, `https://winevault.ua`) | При підключенні свого домену |

Детальна покрокова інструкція деплою: [DEPLOY_RAILWAY.md](DEPLOY_RAILWAY.md).

---

## 💻 Локальний запуск та тестування

```bash
# 1. Встановлення залежностей
pip install -r requirements.txt

# 2. Застосування міграцій
python manage.py migrate

# 3. Створення адміністратора
python manage.py createsuperuser

# 4. Запуск тестів та лінтера
ruff check .
python manage.py test

# 5. Компіляція стилів SCSS (за потреби)
npx sass --no-source-map src/scss/vault.scss static/css/vault.css
```
