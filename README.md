# 🤖 1688 Agent — Полная инструкция по установке

## Что это?
Система для автоматического парсинга товаров с 1688.com (Alibaba для Китая).
Собирает: названия, цены, характеристики, изображения, поставщиков.

## Архитектура
```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│  Frontend   │────▶│   Backend    │────▶│  Playwright   │
│  (React UI) │     │  (FastAPI)   │     │  (Браузер)    │
│  :8101      │     │  :8100       │     │               │
└─────────────┘     └──────┬───────┘     └──────────────┘
                           │
                    ┌──────▼───────┐     ┌──────────────┐
                    │   SQLite     │     │    noVNC      │
                    │  (products)  │     │  (логин)      │
                    └──────────────┘     │  :8102        │
                                        └──────────────┘
                    ┌──────────────┐
                    │     n8n      │──── webhook ──▶ Backend
                    │  (ваш порт) │
                    └──────────────┘
```

## Порты
| Сервис      | Порт  | Назначение                     |
|-------------|-------|--------------------------------|
| Backend API | 8100  | FastAPI + Playwright            |
| Frontend UI | 8101  | Панель управления               |
| noVNC       | 8102  | Ручной логин в браузере         |
| n8n         | ваш   | Автоматизация (уже установлен)  |

---

## Шаг 1: Загрузка проекта на сервер

### Вариант A: через Git (рекомендуется)
```bash
# На сервере
cd /opt
git clone <ваш-репозиторий> 1688-agent
cd 1688-agent
```

### Вариант B: через SCP (если нет git)
```bash
# На вашем компьютере
scp -r ./1688-agent root@ВАШ_IP:/opt/1688-agent

# На сервере
cd /opt/1688-agent
```

### Вариант C: создать файлы вручную
```bash
# На сервере
mkdir -p /opt/1688-agent
cd /opt/1688-agent

# Создайте все файлы из архива вручную
# (структура файлов описана в конце этого документа)
```

---

## Шаг 2: Подготовка сервера

```bash
# Обновляем систему
sudo apt update && sudo apt upgrade -y

# Проверяем Docker
docker --version
docker compose version

# Если Docker Compose нет (v2):
sudo apt install docker-compose-plugin

# Создаём нужные папки
cd /opt/1688-agent
mkdir -p data browser-profile downloads
chmod -R 777 data browser-profile downloads
```

---

## Шаг 3: Запуск

```bash
cd /opt/1688-agent

# Первый запуск (будет качать образы, ~5-10 минут)
docker compose up -d --build

# Смотрим логи (Ctrl+C чтобы выйти)
docker compose logs -f
```

### Проверяем что всё запустилось:
```bash
docker compose ps
```

Должно быть 4 контейнера в статусе "Up":
- 1688-backend
- 1688-frontend
- 1688-browser
- 1688-novnc

---

## Шаг 4: Первый логин на 1688

**Это самый важный шаг!** Нужно один раз залогиниться вручную.

1. Откройте панель управления: `http://ВАШ_IP:8101`
2. Перейдите на вкладку **🔐 Логин**
3. Нажмите **"Открыть страницу логина"**
4. Откройте noVNC: `http://ВАШ_IP:8102`
5. В noVNC появится браузер со страницей логина 1688
6. Залогиньтесь своим аккаунтом
7. Если появится капча — пройдите её (это нормально при ручном входе)
8. Вернитесь в панель и нажмите **"Проверить логин"**
9. Должно показать ✅ "Залогинен"

> **Почему капча не будет при автоматизации?**
> Потому что Playwright использует тот же профиль браузера (куки, localStorage),
> что и при вашем ручном входе. Для 1688 это выглядит как обычный возврат
> того же пользователя в тот же браузер.

---

## Шаг 5: Первый парсинг

1. В панели перейдите на вкладку **🤖 Парсинг**
2. Установите количество страниц (начните с 1-2 для теста)
3. Нажмите **"Запустить парсинг"**
4. Следите за прогрессом в реальном времени
5. Результаты появятся на вкладке **📦 Товары**

### Парсинг одного товара:
1. Скопируйте URL товара с 1688.com
2. Вставьте в поле на вкладке **🤖 Парсинг**
3. Нажмите **"Парсить"**

---

## Шаг 6: Настройка n8n

### Создание webhook в n8n:

1. Откройте n8n
2. Создайте новый workflow
3. Добавьте ноду **Schedule Trigger**:
   - Выберите периодичность (например, каждые 6 часов)

4. Добавьте ноду **HTTP Request** (запуск парсинга):
   - Method: `POST`
   - URL: `http://1688-backend:8000/api/webhook/n8n/trigger`
     (или `http://ВАШ_IP:8100/api/webhook/n8n/trigger` если n8n снаружи Docker)
   - Body Type: JSON
   - Body:
     ```json
     {
       "task_type": "parse_favorites",
       "params": { "max_pages": 10 }
     }
     ```

5. (Опционально) Добавьте ещё одну **HTTP Request** для получения результатов:
   - Method: `GET`
   - URL: `http://1688-backend:8000/api/webhook/n8n/products?limit=50`

6. (Опционально) Добавьте ноду отправки уведомлений (Telegram, Email и т.д.)

### Важно: сеть Docker
Если n8n работает в том же Docker, добавьте его в сеть `agent-net`.
В docker-compose n8n добавьте:
```yaml
networks:
  - agent-net

# И в корне файла:
networks:
  agent-net:
    external: true
```

---

## Шаг 7: Настройка безопасности

### Закрытие портов (важно!)
```bash
# Устанавливаем UFW если нет
sudo apt install ufw -y

# Разрешаем SSH
sudo ufw allow 22

# Разрешаем только нужные порты
sudo ufw allow 8101   # Frontend UI
# НЕ открывайте 8100 (API) и 8102 (noVNC) наружу без пароля!

# Включаем файрвол
sudo ufw enable
```

### Рекомендуется: Nginx reverse proxy с паролем
```bash
sudo apt install nginx apache2-utils -y

# Создаём пароль
sudo htpasswd -c /etc/nginx/.htpasswd admin

# Конфигурация nginx
sudo nano /etc/nginx/sites-available/1688-agent
```

Содержимое:
```nginx
server {
    listen 80;
    server_name ваш-домен.com;  # или IP

    # Панель управления
    location / {
        auth_basic "1688 Agent";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://localhost:8101;
        proxy_set_header Host $host;
    }

    # API
    location /api/ {
        auth_basic "1688 Agent";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://localhost:8100/api/;
    }

    # WebSocket
    location /ws {
        proxy_pass http://localhost:8100/ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # noVNC
    location /novnc/ {
        auth_basic "1688 Agent";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://localhost:8102/;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/1688-agent /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

---

## Частые проблемы и решения

### ❌ "Не залогинен" после логина
- Проверьте что browser-profile папка доступна для записи: `chmod -R 777 browser-profile`
- Перезапустите backend: `docker compose restart backend`

### ❌ noVNC не открывается
- Проверьте порт: `docker compose logs novnc`
- Попробуйте: `docker compose restart novnc`

### ❌ Капча при автоматическом парсинге
- Увеличьте задержки в настройках (delay_min: 3-5, delay_max: 8-10)
- Залогиньтесь заново через noVNC
- Убедитесь что используется один и тот же browser-profile

### ❌ Ошибка "Browser not found"
- `docker compose exec backend playwright install chromium`
- `docker compose restart backend`

### ❌ Пустые данные при парсинге
1688 часто меняет вёрстку. Может потребоваться обновить селекторы в `scraper.py`.

---

## Полезные команды

```bash
# Статус контейнеров
docker compose ps

# Логи конкретного сервиса
docker compose logs -f backend

# Перезапуск
docker compose restart

# Полная пересборка
docker compose down
docker compose up -d --build

# Бэкап базы данных
cp data/products.db data/products_backup_$(date +%Y%m%d).db

# Зайти внутрь контейнера
docker compose exec backend bash
```

---

## Структура проекта

```
1688-agent/
├── docker-compose.yml        # Оркестрация всех сервисов
├── data/                     # SQLite база данных
│   └── products.db           # (создаётся автоматически)
├── browser-profile/          # Профиль браузера (куки, сессия)
├── downloads/                # Скачанные изображения
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py               # FastAPI приложение
│   ├── models.py             # Модели БД
│   └── scraper.py            # Парсер 1688
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── index.css
        └── App.jsx           # React UI
```
