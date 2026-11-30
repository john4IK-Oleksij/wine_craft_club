# 📜 SPECS: Wine Vault — Елітний маркетплейс авторських вин та винний клуб
> **Технічна специфікація фінального проєкту (Final-DZ_24) — ВЕРСІЯ 2.0 (HARDENED)**  
> **Статус:** Комерційний стандарт (чистий проєкт для здачі замовнику з посиленням безпеки)  
> **Стек:** Python 3.12+, Django 5.2/6.1, DRF, ReportLab Platypus, uv, Ruff, PostgreSQL (Railway) + Railway Volume.  
> **Поштовий транспорт:** Реальний Gmail SMTP (`smtp.gmail.com`).  
> **Цілі безпеки:** OWASP Top 10 (2024) compliance, IDOR/BOLA mitigation, GDPR-ready, JWT hardening, XSS prevention.

---

## 🎨 Стандарти верстки та Frontend-архітектура (Обов'язковий стандарт)

1. **Читабельність для стороннього розробника:**
   * Чистий, чітко структурований семантичний код без заплутаних конструкцій, зайвих обгорток та надлишкових селекторів. Будь-який сторонній розробник має бачити логіку інтерфейсу з першого погляду.
2. **Без зовнішніх UI-бібліотек та фреймворків:**
   * Жодних Bootstrap, Tailwind, Material UI чи інших сторонніх CSS-бібліотек. Виключно авторська стилізація.
3. **Сувора БЕМ-структура та обов'язкова SCSS-вкладеність (True BEM Nesting):**
   * Вихідний код ведеться виключно в SCSS (`src/scss/vault.scss`).
   * Заборонено писати пласкі, розрізнені селектори («кашу»). Кожен логічний блок інкапсулює свої елементи та модифікатори через символ амперсанда `&`:
   ```scss
   // Обов'язковий стандарт вкладеності SCSS:
   .vault-header {
     // стилі блоку-батька
     &__container {
       // контейнер блоку
     }
     &__brand {
       &__logo { ... }
       &__title {
         span { ... }
       }
     }
     &__menu {
       // навігація хедера
     }
   }

   .vault-menu {
     &__list { ... }
     &__item { ... }
     &__link {
       &:hover { ... }
       &--active { ... }
     }
   }
   ```
4. **Класи для кожного HTML-тегу (No Naked Tags):**
   * Жодних неконтрольованих глобальних стилів по голих HTML-тегах (`h1`, `p`, `span`, `div`). Кожен тег має свій чіткий БЕМ-клас, який відповідає ієрархії блоку.
5. **Повна заборона зображень та SVG у стилях (No Images or SVG in CSS/SCSS):**
   * У таблицях стилів (SCSS/CSS) заборонено використовувати зображення та SVG (жодних `background-image: url(...)`, CSS-спрайтів чи SVG у коді стилів). Єдиний допустимий виняток — базовий повноекранний фон сайту на рівні `body` (освітлений на 20%).
   * Усі зображення, фотографії та логотипи розміщуються виключно в HTML-розмітці через семантичний тег `<img>`.
   * Усі SVG-іконки та графіка розміщуються виключно в HTML (інлайн-тегами `<svg>` або `<img src="...svg">`), а не в CSS.
   * Для будь-яких контентних вікон, карток та блоку Hero (`.vault-hero`, `.vault-card`, `.wine-card`) фонові зображення повністю відсутні — використовується чистий ефект матового скла (`glassmorphism`: напівпрозорий `rgba` + `backdrop-filter: blur(...)`).
6. **Розміри виключно в `px` (No `rem`):**
   * Усі розміри шрифтів, відступи (`padding`, `margin`), радіуси заокруглень та розміри контейнерів задаються строго в `px` для прецизійного контролю верстки на будь-яких екранах.
7. **Абсолютна заборона inline-стилів (No Inline Styles):**
   * Усі атрибути `style="..."` повністю вилучені з усіх HTML-шаблонів без винятків. Усі стилі виносяться в SCSS.
8. **Чистота збірки та жодних «милиць» (No `!important`):**
   * Будь-які модифікації стилів та адаптив вирішуються специфічністю БЕМ-модифікаторів (`&--modifier`), використання `!important` суворо заборонено.
   * Вихідний `src/scss/vault.scss` компілюється в один чистий продакшн-файл `static/css/vault.css`.
   * Папка `static/` містить лише зібрані веб-активи (`css/`, `img/`, `js/`), без вихідників.

---

## 1. Загальний опис проєкту та комерційні вимоги

**«Wine Vault»** — це повнофункціональний маркетплейс крафтових вин та закритий клуб сомельє. Проєкт створюється за суворими комерційними стандартами:
1. **Абсолютно чистий старт та нульова толерантність до паролів/демо-даних (Zero Hardcoded Data & Zero Credentials):**  
   * **Повна заборона паролів та користувачів у коді/файлах конфігурації:**  
     - У репозиторії, коді Python, міграціях, фікстурах, файлах `.env` чи будь-яких скриптах КАТЕГОРИЧНО ЗАБОРОНЕНО зберігати будь-які паролі, облікові записи розробників чи демо-користувачів (`VAULT_ADMIN_PASSWORD`, `SOMMELIER_PASSWORD`, `Simon`, `Pierre`, `Aleks`).
     - Тестування виконується виключно в ізольованій пам'яті тестової бази даних Django (`python manage.py test`), яка автоматично знищується після завершення. Жодних тестових чи демо-записів не повинно зберігатися у робочій базі або файлах!
   * **Жодних статичних фікстур чи сідерів:**  
     - Жодних команд на зразок `setup_dev_passwords`, `seed_wines` чи файлів `initial_data.json`.
     - Жодних статичних випадаючих списків зображень (`IMAGE_CHOICES`).
     - База даних стартує 100% чистою (0 користувачів, 0 вин). Перший адміністратор створюється власником самостійно на Railway через `createsuperuser`. Усі вина, автори та описи додаються виключно динамічно через вебінтерфейс.
2. **Безпечні ідентифікатори (Public-ID / `slug-uuid`):**  
   * Жодних відкритих цілочислових ID (`/wines/1/`). Посилання на товари мають вигляд: `/wines/<slug>-<uuid:short>/` (наприклад, `/wines/chateau-noir-reserve-2014-a1b2c3d4/`). Захист від IDOR/скрейпінгу та максимальне SEO.
3. **Сувора валідація на всіх рівнях:**  
   * Усі форми та поля моделей валідуються як у базі даних (`CheckConstraint`), так і в Django-валідаторах (`rating` 1–100, `price > 0`, `1900 <= year <= поточний рік`, формати файлів, розмір зображень до 5 МБ).
4. **Хмарне медіасховище (Railway Volume):**  
   * Справжнє завантаження фотографій з телефону/ПК через `models.ImageField(upload_to="wines/%Y/%m/")`.
   * Збереження на постійний диск Railway Volume (`/app/media`), що не втрачає файли під час повторних деплоїв.
5. **Реальний поштовий сервер (Gmail SMTP):**  
   * Жодних моків: відправка чеків покупцям, зв'язок «Покупець ➔ Сомельє» та апеляції до Метра через захищений TLS-канал Gmail SMTP.
6. **Повноцінний цикл E-Commerce для покупця:**  
   * Реєстрація з чекбоксом маркетингової розсилки.
   * Кошик із гнучким керуванням кількістю.
   * Оформлення замовлення з адресою, способом доставки (Нова Пошта / кур'єр / самовивіз) та трекінгом статусів.
   * Захист від заблокованих сомельє: автоблокування покупки товарів у кошику.
   * Видалення акаунта за стандартом GDPR (анонімізація з безпечним збереженням фінансової історії для адміна).

---

## 2. Модель акторів та ієрархія ролей (RBAC)

```mermaid
flowchart TD
    Admin["1. Власник / Адміністратор (Admin)\n- Створюється першим через createsuperuser\n- Повний контроль системи, фінансової звітності та модераторів"]
    Chief["2. Головний Сомельє / Метр льоху (Chief Sommelier)\n- Призначається Адміністратором\n- Публікує експертні статті 'А чи ви знали?..'\n- Виставляє метр-оцінку якості (Master Rating 1-100)\n- Модерує/блокує сомельє (Soft Lock) та розглядає апеляції"]
    Sommelier["3. Автор-Сомельє (Sommelier / Seller)\n- Додає пляшки зі справжніми фото (ImageField на Volume)\n- Керує ціною та залишками на складі (stock)\n- Отримує приватні запити покупців на свій Gmail\n- При блокуванні: замороження карток та зупинка продажів"]
    Buyer["4. Покупець / Колекціонер (Buyer / Customer)\n- Реєструється самостійно з опцією щотижневої розсилки\n- Керує кошиком, оформлює замовлення з адресою доставки\n- Отримує email-підтвердження покупки та PDF-паспорт\n- Має право на видалення профілю (GDPR анонімізація)"]

    Admin --> Chief
    Chief --> Sommelier
    Sommelier --> Buyer
```

---

## 3. Специфікація моделей даних (Чиста архітектура)

### 3.1. Користувачі та Профілі (`accounts`)
* **`User` (розширений або зв'язаний з `UserProfile`):**
  * `role`: `buyer`, `sommelier`, `chief`, `admin` (дефолт `buyer`).
  * `is_subscribed`: `BooleanField(default=False)` — чекбокс згоди на щотижневі розсилки при реєстрації.
  * `phone`: `CharField(max_length=20, blank=True)` — валідований телефон для доставки.
  * `tokens_valid_from`: `DateTimeField(null=True)` — відсічка JWT-сесій.
* **`SommelierProfile` (створюється тільки для сомельє):**
  * `user`: `OneToOneField(User, on_delete=models.CASCADE)`.
  * `winery_name`: Назва шато/виноробні.
  * `bio`: Досвід та опис теруару.
  * `contact_email`: Email для сповіщень від покупців (дефолт `user.email`).
  * `is_suspended`: `BooleanField(default=False)` — прапорець модерації.
  * `suspension_reason`: Причина блокування Метром.

### 3.2. Вина та Склад (`wines.Wine`)
* **Ідентифікатори:**
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)` — публічний токен.
  * `slug`: `SlugField(max_length=255, unique=True)` — формується як `title-year-shortuuid`.
* **Поля та валідатори:**
  * `title`: Назва (макс 200 символів, обов'язкове).
  * `winery`: Виноробня (макс 150 символів).
  * `region`: Регіон походження.
  * `year`: `PositiveIntegerField` + валідатори `MinValueValidator(1900)`, `MaxValueValidator(поточний_рік)`.
  * `wine_type`: `red`, `white`, `rose`, `sparkling`, `dessert`.
  * `grape`: Сорт винограду.
  * `price`: `DecimalField(max_digits=10, decimal_places=2)` + `MinValueValidator(Decimal("0.01"))`.
  * `stock`: `PositiveIntegerField(default=1)` + `MinValueValidator(0)` (залишок на складі).
  * `rating`: `PositiveSmallIntegerField(default=90)` + валідатори `MinValueValidator(1)`, `MaxValueValidator(100)`.
  * `master_rating`: `PositiveSmallIntegerField(null=True, blank=True)` + `1..100`.
  * `tasting_notes`: Опис смаку, аромату, післясмаку.
  * `image`: `ImageField(upload_to="wines/%Y/%m/")` — збереження на Railway Volume. Валідація: тільки JPG, PNG, WEBP, розмір до 5 МБ.
  * `sommelier`: `ForeignKey(User, on_delete=models.CASCADE)`.
  * `is_active`: `BooleanField(default=True)`.
* **Обмеження рівня СУБД (`CheckConstraint`):**
  * `price > 0`
  * `stock >= 0`
  * `rating BETWEEN 1 AND 100`

### 3.3. Кошик, Замовлення та Доставка (`orders`)
* **`Cart` & `CartItem`:**
  * Кошик прив'язаний до сесії або до `User`.
  * При відкритті кошика виконується перевірка: якщо `wine.sommelier.sommelier_profile.is_suspended == True`, товар позначається як «Недоступний», кнопка покупки вимикається, сума позиції не враховується.
* **`Order`:**
  * `public_id`: `UUIDField(default=uuid.uuid4, unique=True)`.
  * `user`: `ForeignKey(User, on_delete=models.SET_NULL, null=True)` (щоб історія замовлення жила навіть після видалення профілю покупця).
  * `buyer_name`, `buyer_email`, `buyer_phone`: знімок контактів на момент замовлення.
  * **Доставка:**
    * `delivery_method`: `nova_poshta_branch` (Відділення НП), `nova_poshta_locker` (Поштомат), `courier` (Кур'єр), `pickup` (Самовивіз із бутіка).
    * `city`: Місто доставки.
    * `destination`: Номер відділення/поштомату або повна адреса.
    * `tracking_number`: `CharField(blank=True)` — номер ТТН для відстеження.
    * `status`: `pending` (Нове), `processing` (Збирається сомельє), `shipped` (Передано в доставку), `delivered` (Доставлено), `canceled` (Скасовано).
  * `total_price`: Загальна сума замовлення.
  * `created_at`: Час створення.
* **`OrderItem`:**
  * Фіксує назву вина, ціну за одиницю та кількість на момент покупки.
  * Атомарне списання зі складу при оформленні через вираз Django `F("stock") - quantity`.

### 3.4. Комунікація покупця з сомельє (`wines.WineInquiry`)
* Покупець на сторінці пляшки натискає *"Запитати автора-сомельє"*.
* Модель або форма з полями: `wine`, `buyer_name`, `buyer_email`, `question_text`.
* Через **Gmail SMTP** лист миттєво доставляється на контактний email відповідного сомельє з темою: *«[Wine Vault] Питання щодо пляшки {wine.title}»*.

---

## 4. Інфраструктура та Медіа на Railway

* **Диск Railway Volume:**
  * Точка монтування: `/app/media`.
  * Налаштування Django:
    ```python
    MEDIA_URL = "/media/"
    MEDIA_ROOT = os.getenv("MEDIA_ROOT", BASE_DIR / "media")
    ```
* **Роздача медіафайлів:**
  * Локально: через `django.conf.urls.static.static`.
  * На продакшні: WhiteNoise або сервірування через Django View/Nginx.

---

## 5. Поштова підсистема (Gmail SMTP)

Конфігурація у `settings.py` (зі змінними з `.env`):
```python
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")          # Ваш робочий Gmail
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")  # 16-значний Google App Password
DEFAULT_FROM_EMAIL = f"Wine Vault <{os.getenv('EMAIL_HOST_USER')}>"
```
**Сценарії відправки листів:**
1. Покупцю: підтвердження замовлення з деталями доставки + вкладений PDF-паспорт вина.
2. Сомельє: сповіщення про нове замовлення його пляшки або повідомлення від покупця.
3. Головному Сомельє: сповіщення про нове звернення/апеляцію від сомельє.

---

## 7. 🔐 Посилення Безпеки та Захист від Атак (HARDENED SECURITY v2.0)

### 7.1. Управління Секретами (Zero Hardcoded Credentials)
* **Secret Key Management:**
  * `SECRET_KEY` НЕ ПОВИННА бути у файлах коду чи `.env` файлах, що закомічені в git
  * На локалі: `SECRET_KEY` генерується один раз у `.env.local` (`.gitignore` це файл)
  * На Railway: `SECRET_KEY` ОБОВ'ЯЗКОВО встановлюється у змінних оточення Railway Dashboard
  * Альтернатива: використовувати `django-environ` з бросанням `ImproperlyConfigured` якщо SECRET_KEY не знайдена
  ```python
  SECRET_KEY = env.str("SECRET_KEY")  # Бросить помилку, якщо не є
  # Ніякого fallback, ніякого дефолту!
  ```

### 7.2. DEBUG Mode Hardening
* **Production-Safe Defaults:**
  * `DEBUG = False` на Railway (дефолт!)
  * Явно встановити `DJANGO_DEBUG=True` лише в `.env.local` для локальної розробки
  * Аудит: `DEBUG` ніколи не має бути `True` на продакшні, скинути на `False` як точку захисту
  ```python
  DEBUG = env.bool("DJANGO_DEBUG", default=False)  # ✅ Дефолт = False!
  ```

### 7.3. IDOR / BOLA Защита
* **Всі Views з об'єктами повинні мати авторизацію:**
  * `DetailView` для замовлень, досьє сомельє, історії — ОБОВ'ЯЗКОВО `LoginRequiredMixin`
  * `get_queryset()` ВСІХ наслідків `ListView` ОБОВ'ЯЗКОВО фільтрує за поточним користувачем
  * `get_object()` у `DetailView` ОБОВ'ЯЗКОВО перевіряє `request.user == obj.owner` (або `is_staff`)
  ```python
  class OrderDetailView(LoginRequiredMixin, DetailView):
      def get_queryset(self):
          return Order.objects.filter(user=self.request.user)
  ```
  * API ViewSets: `IsOwnerOrStaff` перпроверка на `has_object_permission()`
  * Soft Lock для сомельє: заборонити модифікацію своєї ж суспензії (self-protection)

### 7.4. XSS Prevention (Output Escaping)
* **Обов'язкові практики:**
  * Всі user-provided дані у шаблонах автоматично екрануються Django ({{ variable }})
  * В Python коді для HTML construction: використовувати `escape()` перед `mark_safe()`
  * У `WineStory.formatted_content`: замість регулярних виразів + `mark_safe()`, використовувати `django.utils.html.conditional_escape()` або biblioteca для markdown
  * JSON responses: користуватися `JsonResponse()` (захищена від XSS за замовчуванням)
  ```python
  # ❌ Небезпечно:
  html = f"<p>{user_text}</p>"
  return mark_safe(html)
  
  # ✅ Безпечно:
  from django.utils.html import escape
  safe_text = escape(user_text)
  return mark_safe(f"<p>{safe_text}</p>")
  ```

### 7.5. Race Condition Protection (Stock Management)
* **Атомарні операції для складу:**
  * `AddToCartView`: Перевірка `wine.stock > 0` повинна бути ВСЕРЕДИНІ транзакції, не до неї
  * `CheckoutView`: Використовувати `SELECT FOR UPDATE` перед списанням:
  ```python
  with transaction.atomic():
      wine = Wine.objects.select_for_update().get(pk=wine_id)
      if wine.stock >= quantity:
          wine.stock = F('stock') - quantity
          wine.save()
  ```
  * `CartItem.quantity` ніколи не може перевищувати залишок на момент checkout'у (повторна перевірка)

### 7.6. Email Header Injection Prevention
* **Обов'язково використовувати `clean_email_subject()`:**
  ```python
  def clean_email_subject(subject: str) -> str:
      return " ".join(subject.replace("\r", " ").replace("\n", " ").split()).strip()
  ```
* **Всі емейли отримувачів валідувати:**
  ```python
  from django.core.exceptions import ValidationError
  from django.core.validators import validate_email
  
  for recipient in recipient_list:
      validate_email(recipient)
  ```

### 7.7. JWT/API Security
* **Token Management:**
  * JWT Access tokens: 15 хвилин TTL
  * JWT Refresh tokens: 7 днів TTL (зберігаються у BlackList при logout)
  * Всі API endpoints повинні перевіряти токени через `IsAuthenticated` перпроверка
  * Password changes / Profile updates: зновуinvalidate токени через `tokens_valid_from` (Ітерація 2)
  ```python
  class ChangePasswordView(APIView):
      def post(self, request):
          user.profile.tokens_valid_from = now_utc  # Миттєвий logout
          user.profile.save()
          return Response({"detail": "Password changed, re-login required"})
  ```

### 7.8. Logging & Monitoring (Security Audit Trail)
* **Обов'язкова логізація:**
  * Усі невдалі спроби авторизації: `logger.warning(f"Failed login attempt for {username}")`
  * Усі IDOR/BOLA спроби: `logger.error(f"Unauthorized access attempt: user {user.id} tried to access {obj_type} {obj_id}")`
  * Усі модерації (Soft Lock): `logger.info(f"Suspended sommelier {somm_id} by {admin_id}: reason={reason}")`
  * Усі видалення акаунтів: `logger.info(f"User {user.id} deleted profile, anonymized to {anonymized_username}")`
  * Email failures: `logger.error(f"Email send failed: subject={subject}, recipients={recipients}, error={error}")`

### 7.9. Email Delivery Reliability
* **Retry Mechanism for Email:**
  * Email failures НЕ мають пропадати без логу
  * Використовувати Celery або встроєне рішення для retry:
  ```python
  from django.core.mail import EmailMessage
  
  def send_with_retry(email_message, max_retries=3):
      for attempt in range(max_retries):
          try:
              email_message.send()
              logger.info(f"Email sent successfully to {email_message.to}")
              return True
          except Exception as e:
              logger.warning(f"Email retry {attempt+1}/{max_retries} failed: {e}")
      logger.error(f"Email delivery failed after {max_retries} attempts")
      return False
  ```

### 7.10. API Documentation & Rate Limiting
* **API Specification:**
  * REST endpoints задокументовані через Swagger/OpenAPI (drf-spectacular)
  * Версіонування API: `/api/v1/` (future-proof для v2)
  * Error responses: RFC 9457 Problem Details format (вже реалізовано, посилити)
* **Rate Limiting (Optional but Recommended):**
  * `django-ratelimit` або встроєна DRF throttling на API endpoints
  * Захист від брутфорс атак: Max 5 login attempts за 5 хвилин

---

## 6. GDPR & Видалення акаунта

* **Видалення профілю покупцем:**
  * Кнопка в особистому кабінеті покупця: *«Видалити мій профіль»*.
  * Модальне вікно попередження про незворотність дії.
  * **Логіка обробки:**
    * Акаунт покупця деактивується (`is_active = False`).
    * Персональні дані анонімізуються (`username = f"deleted_{uuid}"`, `email = f"anonymized_{uuid}@vault.local"`, пароль стирається).
    * `Order.user` залишається збереженим або стає `SET_NULL`, що зберігає комерційну звітність магазину без порушення права клієнта на забуття.
