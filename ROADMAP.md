# 🗺️ ROADMAP: Wine Vault — Покроковий план реалізації (13 Ітерацій — HARDENED v2.0)
> **Фінальний проєкт курсу (Final-DZ_24) / Комерційний реліз з посиленням безпеки**  
> **Методологія:** Ітеративна розробка з обов'язковою демонстрацією та погодженням замовником перед переходом до наступного кроку.  
> **Головна вимога:** Жодних паролів у файлах чи коді, жодних тестових/демо-користувачів чи записів у базі даних (тести не зберігають дані), нуль хардкоду. Чистий запуск (Railway Volume, Gmail SMTP, slug-uuid, валідатори, 100% чиста БД для наповнення користувачем).  
> **Стандарти верстки:** Чистий код без бібліотек, сувора БЕМ-структура з обов'язковою SCSS-вкладеністю (True BEM Nesting: `.block { &__element { &--modifier } }`), вихідники виключно в `src/scss/`, класи на кожному HTML-тезі, повна заборона зображень та SVG у стилях (усі фото та SVG виключно в HTML, вікна без фону — чистий blur+rgba), розміри строго в `px`, без inline-стилів, нуль `!important`, єдиний чистий `static/css/vault.css`.  
> **Безпека (v2.0):** OWASP Top 10, IDOR/BOLA mitigation, XSS prevention, JWT hardening, Email injection protection, Logging & Monitoring, Race condition safety.  
> **Специфікація:** [SPECS.md](SPECS.md)

---

## 📌 Загальна панель прогресу (13 Ітерацій)

- [x] **Ітерація 1:** Базова підготовка середовища, перевірки та стилізовані сторінки помилок (404/500 з `404-1.png`)
- [x] **Ітерація 2:** Модель користувача, 4 ролі (RBAC), кабінет покупця (підписка, валідація, GDPR-видалення)
- [x] **Ітерація 3:** Сутність `Wine`: безпечний `slug-uuid`, `ImageField` (Railway Volume), повна валідація та очищення від мокових списків
- [x] **Ітерація 4:** Розділ «А чи ви знали?..» (`WineStory`) та кабінет публікацій Головного Сомельє
- [x] **Ітерація 5:** Кабінет сомельє: UX "Замороженого льоху", форма зв'язку «Покупець ➔ Сомельє» та апеляції до Метра
- [x] **Ітерація 6:** Реальний поштовий рушій Gmail SMTP: налаштування TLS, захист заголовків та поштові транзакції
- [x] **Ітерація 7:** Кошик (`Cart`), Оформлення замовлення (`Order`), вибір доставки (Нова Пошта/кур'єр/самовивіз) та захист від заблокованих товарів
- [x] **Ітерація 8:** Генерація PDF «Винного паспорта замовлення» (ReportLab Platypus) у буфері пам'яті
- [x] **Ітерація 9:** REST API шар (DRF): ViewSets, кастомні пермішени, BOLA-захист та RFC 9457
- [x] **Ітерація 10:** Фінальний деплой на Railway: підключення Volume `/app/media`, чистий запуск СУБД, створення адміністратора
- [x] **Ітерація 11 (HARDENING v2.0):** Усунення 5 критичних уязвімостей безпеки: SECRET_KEY, IDOR, DEBUG mode, XSS, Race conditions
- [x] **Ітерація 12 (SECURITY AUDIT):** Логування, моніторинг, email retry, API документація, тестування на безпеку
- [ ] **Ітерація 13 (PRODUCTION READY):** Фінальна перевірка, налаштування Railway з hardened parameters, smoke testing

---

## 🛠️ Детальний план кожної ітерації

---

### [x] ІТЕРАЦІЯ 1: Базова підготовка середовища, конфігурація та сторінки помилок (404/500)
* **Мета:** Налаштувати чисте середовище, підтримку статичних файлів і реалізувати атмосферні сторінки помилок.
* **Підпункти:**
  - [x] 1.1. Аудит середовища: перевірка залежностей у `pyproject.toml`, активація віртуального оточення, лінтер `Ruff`.
  - [x] 1.2. Інтеграція фону `static/img/404-1.png` у дизайн помилок.
  - [x] 1.3. Створення шаблону `templates/404.html` з ефектом матового скла (`glassmorphism`).
  - [x] 1.4. Створення шаблону `templates/500.html` у тому самому стилі.
  - [x] 1.5. Налаштування `handler404` та `handler500` у `config/urls.py` і тестування рендерингу.
* **Критерій готовності (Done):** Сторінка 404/500 відчиняється у преміальному стилі ресторану/підземелля.

---

### [x] ІТЕРАЦІЯ 2: 4-рівнева система ролей (RBAC), кабінет покупця та GDPR-анонімізація
* **Мета:** Реалізувати чисту систему користувачів без зашитих паролів чи імен, підтримку маркетингової підписки та безпечне видалення профілю.
* **Підпункти:**
  - [x] 2.1. Додавання ролей `Role`: `BUYER` (дефолт), `SOMMELIER`, `CHIEF_SOMMELIER`, `ADMIN`.
  - [x] 2.2. Поля профілю покупця: `phone` (з валідацією формату), `is_subscribed` (чекбокс на щотижневі винні розсилки при реєстрації).
  - [x] 2.3. Форма реєстрації покупця: повна валідація (email, вимоги до надійності пароля, обов'язкові поля).
  - [x] 2.4. `SommelierProfile`: прив'язка до сомельє, назва шато, біографія, статус модерації `is_suspended` та причина `suspension_reason`.
  - [x] 2.5. Механізм видалення акаунта покупцем: модальне попередження, деактивація акаунта, анонімізація персональних даних (GDPR), збереження історії для адміна.
* **Критерій готовності (Done):** Покупець може зареєструватися, обрати підписку на новини, керувати профілем або безпечно видалити його; сомельє має статус ліцензії.

---

### [x] ІТЕРАЦІЯ 3: Сутність `Wine`: безпечний `slug-uuid`, `ImageField` (Railway Volume) та валідатори
* **Мета:** Повністю позбутися статичного списку `IMAGE_CHOICES` та відкритих числових ID; впровадити сувору валідацію на рівні БД та Django.
* **Підпункти:**
  - [x] 3.1. Генерація безпечного Public-ID: комбінація читабельного слага та унікального хешу: `/wines/<slug>-<uuid:short>/`.
  - [x] 3.2. Заміна поля `image`: видалення `IMAGE_CHOICES` та `CharField`, додавання `ImageField(upload_to="wines/%Y/%m/")`.
  - [x] 3.3. Налаштування `MEDIA_ROOT` та `MEDIA_URL` у `settings.py` під Railway Volume (`/app/media`).
  - [x] 3.4. Валідація зображень: дозволені формати (JPEG, PNG, WebP), ліміт розміру файлу до 5 МБ.
  - [x] 3.5. Валідатори числових полів:
        * `rating`: `MinValueValidator(1)`, `MaxValueValidator(100)`.
        * `price`: `MinValueValidator(Decimal("0.01"))`.
        * `year`: `MinValueValidator(1900)`, `MaxValueValidator(поточний_рік)`.
        * `stock`: `MinValueValidator(0)` (залишок пляшок).
  - [x] 3.6. Обмеження СУБД: додавання `CheckConstraint` на рівні PostgreSQL/SQLite.
* **Критерій готовності (Done):** Будь-який сомельє може завантажити фото зі свого пристрою; адреси сторінок захищені від підбору; неможливо ввести некоректні роки, ціни чи рейтинги.

---

### [x] ІТЕРАЦІЯ 4: Розділ «А чи ви знали?..» (`WineStory`) для Головного Сомельє
* **Мета:** Створити контентний розділ експертних статей від Метра, що підвищує статус магазину.
* **Підпункти:**
  - [x] 4.1. Модель `WineStory` (заголовок, слаг, категорія, текст, обкладинка на Volume, автор-Метр, дата, рекомендоване вино `featured_wine`).
  - [x] 4.2. Публічний каталог статей `WineStoryListView` та сторінка читання `WineStoryDetailView`.
  - [x] 4.3. Блок рекомендації вина під статтею з можливістю переходу до пляшки або замовлення.
  - [x] 4.4. Захищена форма та View для публікації статей виключно для `Role.CHIEF_SOMMELIER`.
* **Критерій готовності (Done):** Метр публікує експертні статті; відвідувачі читають цікавинки про вино і можуть одразу замовити рекомендовану пляшку.

---

### [x] ІТЕРАЦІЯ 5: Кабінет сомельє, Soft Lock UX та форма «Покупець ➔ Сомельє»
* **Мета:** Реалізувати м'яку модерацію сомельє та систему прямої комунікації покупця з виробником.
* **Підпункти:**
  - [x] 5.1. CSS-стилі стану блокування для карток сомельє: `filter: blur(4px) grayscale(60%)`, відключені кнопки дій (`disabled`), банер повідомлення.
  - [x] 5.2. Панель апеляцій у кабінеті сомельє: модель `ChiefInquiry` (тема, повідомлення, статус) для прямого зв'язку з Метром.
  - [x] 5.3. Модальна / інлайн форма на сторінці вина: «Запитати автора-сомельє» (`WineQuestion`), публікація відповідей у картці товару.
  - [x] 5.4. Кабінет модератора для Головного Сомельє: список тікетів, відповідь на апеляцію та зняття блокування в один клік (`/accounts/moderation/`).
  - [x] 5.5. Форматування дат в адмінці Django згідно стандарту `dd/mm/rrrr` (`d/m/Y`) через модуль `config.formats.uk`.
* **Критерій готовності (Done):** Заблокований сомельє бачить заморожений кабінет і може подати апеляцію; покупець може написати сомельє щодо товару; Метр керує модерацією; тести та лінтери проходять 100%.

---

### [x] ІТЕРАЦІЯ 6: Реальний поштовий рушій Gmail SMTP
* **Мета:** Інтегрувати живий транспорт Gmail SMTP для надсилання службових та транзакційних листів.
* **Підпункти:**
  - [x] 6.1. Налаштування `EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"` через порт 587 (TLS) з консольним fallback-режимом для dev-середовища.
  - [x] 6.2. Змінні оточення в `.env` та на Railway: `EMAIL_HOST_USER` та `EMAIL_HOST_PASSWORD` (16-значний Google App Password).
  - [x] 6.3. Шаблони листів (`templates/emails/`):
        * Базовий адаптивний каркас `base_email.html` у темній винній палітрі Wine Vault.
        * Лист покупцю з чеком та деталями замовлення (`order_receipt.html`).
        * Лист сомельє із запитанням від покупця (`sommelier_question.html`).
        * Сповіщення покупця про відповідь сомельє (`buyer_answer.html`).
        * Сповіщення Метра про нову апеляцію сомельє через `transaction.on_commit()` (`chief_inquiry_notice.html`).
        * Сповіщення сомельє про резолюцію Метра (`inquiry_resolution.html`).
  - [x] 6.4. Захист від ін'єкцій email-заголовків (`clean_email_subject`) та модульні тести доставки (`EmailNotificationTests`).
* **Критерій готовності (Done):** Листи реально надходять на пошту без збоїв чи блокувань, із захистом від ін'єкцій заголовків та 100% покриттям тестами.

---

### [x] ІТЕРАЦІЯ 7: Кошик (`Cart`), Оформлення замовлення (`Order`) та Доставка
* **Мета:** Створити цикл e-commerce із захистом складу, вибором способу доставки та блокуванням товарів заморожених сомельє.
* **Підпункти:**
  - [x] 7.1. Модель кошика `Cart` та `CartItem`: додавання, оновлення кількості, видалення позиції.
  - [x] 7.2. Реакція кошика на блокування сомельє: автопозначка «Недоступно для замовлення», деактивація кнопки покупки для цих пляшок.
  - [x] 7.3. Форма оформлення замовлення (Checkout):
        * Спосіб доставки: Нова Пошта (відділення/поштомат), кур'єрська доставка, самовивіз із бутіка.
        * Поля адреси, міста, контактного телефону отримувача.
  - [x] 7.4. Атомарне списання залишків складу: захист від перепродажу через вираз `F("stock") - quantity`.
  - [x] 7.5. Трекінг замовлення для покупця: статуси (`Нове` ➔ `Збирається` ➔ `Відправлено` ➔ `Доставлено`) з полем ТТН.
* **Критерій готовності (Done):** Покупець може додати пляшки у кошик, вказати доставку, оформити покупку та бачити статус відправки у своєму кабінеті.

---

### [x] ІТЕРАЦІЯ 8: Генерація PDF «Винного паспорта замовлення» (ReportLab Platypus)
* **Мета:** Створити ексклюзивний документ-сертифікат для кожного замовлення.
* **Підпункти:**
  - [x] 8.1. Побудова PDF-паспорта в оперативній пам'яті (`io.BytesIO`) за допомогою ReportLab Platypus (логотип, номер замовлення, список вінтажів, рекомендації сомельє).
  - [x] 8.2. Кнопка «Завантажити винний паспорт» в особистому кабінеті покупця.
  - [x] 8.3. Автоматичне прикріплення PDF-файлу до email-підтвердження замовлення через `EmailMessage.attach()`.
* **Критерій готовності (Done):** При купівлі вина покупець отримує стильний брендований PDF-сертифікат на свою пошту та у кабінеті.

---

### [x] ІТЕРАЦІЯ 9: REST API шар (DRF + JWT)
* **Мета:** Забезпечити безпечне API для мобільних додатків або зовнішніх партнерів.
* **Підпункти:**
  - [x] 9.1. Автентифікація SimpleJWT (Access/Refresh токени з ротацією та блеклістом).
  - [x] 9.2. Ендпоінти `/api/v1/wines/`, `/api/v1/stories/`, `/api/v1/cart/`, `/api/v1/orders/`.
  - [x] 9.3. Захист від BOLA/IDOR (покупці бачать лише власні замовлення та кошик).
  - [x] 9.4. Стандартизовані відповіді помилок за стандартом RFC 9457.
* **Критерій готовності (Done):** API працює коректно, покрите тестами та захищене від несанкціонованого доступу.

---

### [x] ІТЕРАЦІЯ 10: Фінальний комерційний деплой на Railway
* **Мета:** Розгорнути чистий комерційний сервіс на платформі Railway з підключеним Volume.
* **Підпункти:**
  - [x] 10.1. Підключення постійного диска Railway Volume з точкою монтування `/app/media`.
  - [x] 10.2. Налаштування змінних оточення на Railway (SECRET_KEY, DATABASE_URL, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, MEDIA_ROOT).
  - [x] 10.3. Чистий запуск міграцій на PostgreSQL без будь-яких тестових сідів.
  - [x] 10.4. Створення першого суперадміністратора через консоль `createsuperuser`.
  - [x] 10.5. Наскрізне тестування: реєстрація реального покупця, додавання вина сомельє із завантаженням фото, оформлення покупки та отримання реального листа на Gmail.
* **Критерій готовності (Done):** Повністю робочий онлайн-маркетплейс на живому домені Railway, готовий до фінальної демонстрації замовнику та викладачу.

---

### [x] ІТЕРАЦІЯ 11: Усунення 5 Критичних Уязвімостей Безпеки (HARDENING v2.0)
* **Мета:** Закрити всі критичні та високопріоритетні дири безпеки відповідно до Аудиту v2.0.
* **Підпункти:**

#### 11.1. 🔴 CRITICAL: Вилучення Hardcoded SECRET_KEY з Repository
  - [ ] 11.1.1. Видалити з `config/settings.py` fallback `"django-insecure-..."`
  - [ ] 11.1.2. Видалити з `.env` файлу (якщо він закомічений) будь-які вмісти SECRET_KEY
  - [ ] 11.1.3. Переписати SECRET_KEY логіку:
    ```python
    if DEBUG:
        # Локально: генерувати або читати з .env.local
        SECRET_KEY = env.str("SECRET_KEY", default=None)
        if not SECRET_KEY:
            raise ImproperlyConfigured("SECRET_KEY must be set in .env.local for DEBUG mode")
    else:
        # Railway: ОБОВ'ЯЗКОВО з оточення, без fallback
        SECRET_KEY = env.str("SECRET_KEY")  # Бросить помилку, якщо не знайдена
    ```
  - [ ] 11.1.4. Оновити `.gitignore`: додати `.env.local`, `.env.production` (никогда не коммітити!)
  - [ ] 11.1.5. Документація для Railway deployment: як встановити SECRET_KEY в Dashboard

#### 11.2. 🟠 HIGH: Виправлення IDOR в OrderDetailView
  - [ ] 11.2.1. Додати `LoginRequiredMixin` до `OrderDetailView`
  - [ ] 11.2.2. Реалізувати `get_queryset()` з фільтрацією:
    ```python
    def get_queryset(self):
        if self.request.user.is_staff or self.request.user.is_superuser:
            return Order.objects.all()
        return Order.objects.filter(user=self.request.user)
    ```
  - [ ] 11.2.3. Тестування: спроба доступу до чужого замовлення має повернути 404

#### 11.3. 🟠 HIGH: Виправлення Слабої Авторизації у Maitre Views
  - [ ] 11.3.1. `MaitreToggleSommelierSuspensionView`: додати explicit permission check після fetch
    ```python
    if not (request.user.is_superuser or request.user.profile.is_chief_sommelier):
        raise PermissionDenied("Only Chief Sommelier can perform this action")
    ```
  - [ ] 11.3.2. `MaitreInquiryResolutionView`: аналогічна перпроверка
  - [ ] 11.3.3. Всі Maitre Views повинні мати `@require_http_methods(["POST"])` та CSRF захист
  - [ ] 11.3.4. Тестування: BOLA попытка від звичайного користувача повинна бути заблокована

#### 11.4. 🟠 HIGH: Виправлення DEBUG=True Default на Production
  - [ ] 11.4.1. Змінити дефолт на `False` у `config/settings.py`:
    ```python
    DEBUG = env.bool("DJANGO_DEBUG", default=False)  # ✅ False is default!
    ```
  - [ ] 11.4.2. Railway Environment Variables: явно встановити `DJANGO_DEBUG=False` (або не встановлювати)
  - [ ] 11.4.3. Оновити `SESSION_COOKIE_SECURE` та `CSRF_COOKIE_SECURE` логіку залежно від DEBUG

#### 11.5. 🟡 MEDIUM: Виправлення Потенціального XSS у formatted_content
  - [ ] 11.5.1. Замінити manual HTML construction на використання `django.utils.html.escape()` та валідацію
  - [ ] 11.5.2. Альтернатива: використовувати `bleach` або `markupsafe` для sanitization
  - [ ] 11.5.3. Тестування XSS: спроба ін'єкції `<script>alert(1)</script>` повинна бути екрана

* **Критерій готовності (Done):** Всі 5 уязвімостей закрити, security audit проходит 100%.

---

### [x] ІТЕРАЦІЯ 12: Логування, Моніторинг та Надійність Email (Security Audit)
* **Мета:** Реалізувати production-grade логування, моніторинг, email retry та API документацію.
* **Підпункти:**

#### 12.1. Logging & Audit Trail
  - [ ] 12.1.1. Налаштувати Python logging в `config/logging.py`:
    ```python
    LOGGING = {
        'version': 1,
        'disable_existing_loggers': False,
        'handlers': {
            'file': {'level': 'WARNING', 'class': 'logging.FileHandler', 'filename': 'wine_vault.log'},
            'console': {'level': 'INFO', 'class': 'logging.StreamHandler'},
        },
        'loggers': {
            'django.security': {'handlers': ['file'], 'level': 'WARNING'},
            'wine_vault': {'handlers': ['file', 'console'], 'level': 'INFO'},
        },
    }
    ```
  - [ ] 12.1.2. Логувати в `accounts/views.py`:
    - Невдалі спроби входу: `logger.warning(f"Failed login: {username}")`
    - IDOR спроби: `logger.error(f"IDOR attempt: user {user_id} accessed {obj_type} {obj_id}")`
    - Soft Lock дії: `logger.info(f"Suspended sommelier {somm_id}")`
    - Видалення акаунтів: `logger.info(f"User deleted: {user_id} -> anonymized")`
  - [ ] 12.1.3. Логувати у `orders/views.py`: `logger.error()` при помилках checkout, логування успішних замовлень

#### 12.2. Email Delivery Reliability
  - [ ] 12.2.1. Реалізувати retry mechanism в `config/emails.py`:
    ```python
    def send_vault_email_with_retry(subject, recipient_list, template_name, context, max_retries=3):
        for attempt in range(max_retries):
            try:
                # ... send logic ...
                return True
            except Exception as e:
                logger.warning(f"Email retry {attempt+1}: {e}")
                if attempt == max_retries - 1:
                    logger.error(f"Email failed after {max_retries} attempts")
                    return False
    ```
  - [ ] 12.2.2. Використовувати retry у всіх email notification функціях
  - [ ] 12.2.3. Альтернатива: інтегрування з Celery для асинхронної доставки

#### 12.3. API Documentation
  - [ ] 12.3.1. Встановити `drf-spectacular` для Swagger/OpenAPI генерації:
    ```bash
    pip install drf-spectacular
    ```
  - [ ] 12.3.2. Налаштувати в `config/settings.py` та `config/api_urls.py`
  - [ ] 12.3.3. Документувати всі API endpoints у views за допомогою docstrings
  - [ ] 12.3.4. Доступність на `/api/schema/swagger/` та `/api/schema/redoc/`

#### 12.4. Rate Limiting (Brute Force Protection)
  - [ ] 12.4.1. Встановити `django-ratelimit` або використовувати DRF built-in throttling:
    ```python
    REST_FRAMEWORK = {
        'DEFAULT_THROTTLE_CLASSES': [
            'rest_framework.throttling.AnonRateThrottle',
            'rest_framework.throttling.UserRateThrottle'
        ],
        'DEFAULT_THROTTLE_RATES': {
            'anon': '100/hour',
            'user': '1000/hour'
        }
    }
    ```
  - [ ] 12.4.2. Rate limit на Login View: max 5 спроб за 15 хвилин

#### 12.5. Security Headers
  - [ ] 12.5.1. Перевірити всі Security Headers у `config/settings.py`:
    - `SECURE_SSL_REDIRECT = True` (на Railway)
    - `SESSION_COOKIE_SECURE = True`
    - `SESSION_COOKIE_HTTPONLY = True`
    - `SESSION_COOKIE_SAMESITE = 'Strict'`
    - `CSRF_COOKIE_SECURE = True`
    - `CSRF_COOKIE_HTTPONLY = True`
    - `X_FRAME_OPTIONS = 'DENY'`
  - [ ] 12.5.2. Додати `Security` middleware для додаткових заголовків

#### 12.6. Testing Security & Race Conditions
  - [ ] 12.6.1. Написати unit тести для IDOR захисту:
    ```python
    def test_order_detail_requires_login():
        order = Order.objects.create(user=user1, ...)
        response = client.get(f"/orders/{order.public_id}/")
        assert response.status_code == 302  # Redirect to login
    
    def test_order_detail_forbids_other_user():
        order = Order.objects.create(user=user1, ...)
        client.login(username='user2', password='...')
        response = client.get(f"/orders/{order.public_id}/")
        assert response.status_code == 404  # Not found (not 200!)
    ```
  - [ ] 12.6.2. Тести race condition: паралельне додавання одного вина двома користувачами
  - [ ] 12.6.3. Запуск всіх тестів: `python manage.py test` (100% pass rate)

* **Критерій готовності (Done):** Логування в продакшні, email надійна, API документована, security headers встановлені, тести на 100%.

---

### [ ] ІТЕРАЦІЯ 13: Фінальна Production-Ready Перевірка та Deployment
* **Мета:** Завершити всі підготовки, провести smoke testing та розгорнути на Railway з hardened parameters.
* **Підпункти:**

#### 13.1. Код Security Audit
  - [ ] 13.1.1. Запуск Ruff linter: `ruff check .` — всі попередження закрити
  - [ ] 13.1.2. Перевірка `python manage.py check --deploy` — всі warnings вирішити
  - [ ] 13.1.3. Запуск всіх тестів: `python manage.py test` — 100% pass
  - [ ] 13.1.4. Сканування залежностей на CVE: `pip-audit` (опціонально)

#### 13.2. Railway Environment Setup (Hardened)
  - [ ] 13.2.1. Усі змінні оточення ОБОВ'ЯЗКОВО встановлені (нема fallback):
    - `SECRET_KEY` ← генерована Django `get_random_secret_key()`
    - `DJANGO_DEBUG=False`
    - `DATABASE_URL` ← PostgreSQL на Railway
    - `EMAIL_HOST_USER` ← Google App Password
    - `EMAIL_HOST_PASSWORD` ← Google App Password (не звичайний пароль!)
    - `ALLOWED_HOSTS` ← `.up.railway.app`, домен кастома
    - `SECURE_SSL_REDIRECT=True`
    - `SECURE_PROXY_SSL_HEADER=HTTP_X_FORWARDED_PROTO,https`
  - [ ] 13.2.2. Перевірити `.env` файл на локалі: `.gitignore` містить `*.env*` (ніколи не коммітити!)

#### 13.3. Database Migrations & Clean Start
  - [ ] 13.3.1. Запустити міграції на Railway PostgreSQL: `railway run python manage.py migrate`
  - [ ] 13.3.2. Перевірити, що БД пуста (0 users, 0 wines, 0 orders) — чисто як наSpec
  - [ ] 13.3.3. Статичні файли зібрати: `python manage.py collectstatic --noinput`

#### 13.4. Smoke Testing (End-to-End)
  - [ ] 13.4.1. Реєстрація нового покупця через веб UI
  - [ ] 13.4.2. Реєстрація нового сомельє з завантаженням фото вина
  - [ ] 13.4.3. Додавання вина у кошик, оформлення замовлення
  - [ ] 13.4.4. Перевірка, що email підтвердження прийшов на пошту
  - [ ] 13.4.5. Завантаження PDF паспорта замовлення
  - [ ] 13.4.6. Перевірка, що заблоковане вино не можна додати у кошик
  - [ ] 13.4.7. API тестування: GET `/api/v1/wines/`, POST `/api/v1/orders/` з JWT токеном

#### 13.5. Monitoring & Alerting (Optional)
  - [ ] 13.5.1. Налаштувати Railway Logs для моніторингу
  - [ ] 13.5.2. Збір помилок через Sentry (опціонально):
    ```bash
    pip install sentry-sdk
    ```
  - [ ] 13.5.3. Email alerts на critical errors

#### 13.6. Documentation & Handoff
  - [ ] 13.6.1. Оновити README з инструкціями deployment
  - [ ] 13.6.2. Документувати всі environment variables на Railway
  - [ ] 13.6.3. API Swagger documentation доступна на `/api/schema/swagger/`
  - [ ] 13.6.4. Написати deployment guide для замовника
  - [ ] 13.6.5. Список всіх логинів (якщо тестові юзери): 🚫 ЖОДЕН LOGIN НЕ ПОВИНЕН ІСНУВАТИ!

* **Критерій готовності (Done):** Проект 100% готовий до production. Усі безпекові вимоги виконані. Дата випуску: готово до демо замовнику та викладачу.

---

## 🎯 Резюме HARDENED v2.0 (Ітерації 11-13)

| Ітерація | Фокус | Результат |
|----------|-------|-----------|
| **11** | 🔴 5 Критичних Уязвімостей | SECRET_KEY, IDOR, DEBUG, XSS, Race Conditions закрити |
| **12** | 🟠 Безпека & Надійність | Логування, Email Retry, API Docs, Security Headers |
| **13** | 🟡 Production Ready | Smoke Testing, Railway Deployment, Documentation |
