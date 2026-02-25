"""
1688 Agent — FastAPI Backend
Главный файл приложения
"""
import asyncio
import json
import os
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, desc, func, update

from models import (
    init_db, async_session,
    Product, AgentTask, AgentConfig, ScheduleJob
)
from scraper import scraper

app = FastAPI(title="1688 Agent API", version="1.0.0")

# CORS для фронтенда
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket подключения для real-time обновлений
ws_connections: list[WebSocket] = []


async def broadcast_ws(data: dict):
    """Отправка данных всем WebSocket клиентам"""
    for ws in ws_connections[:]:
        try:
            await ws.send_json(data)
        except Exception:
            ws_connections.remove(ws)


# ============================================
# Startup
# ============================================
@app.on_event("startup")
async def startup():
    await init_db()
    print("✅ База данных инициализирована")


# ============================================
# WebSocket
# ============================================
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    ws_connections.append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_connections.remove(websocket)


# ============================================
# Статус и логин
# ============================================
@app.get("/api/status")
async def get_status():
    """Общий статус системы"""
    login_status = await scraper.check_login_status()
    async with async_session() as session:
        products_count = await session.scalar(select(func.count(Product.id)))
        tasks_count = await session.scalar(
            select(func.count(AgentTask.id)).filter(AgentTask.status == "running")
        )
    return {
        "login": login_status,
        "products_count": products_count,
        "active_tasks": tasks_count,
        "browser_running": scraper.browser is not None,
    }


@app.post("/api/login/start")
async def start_login():
    """Открыть страницу логина для ручного входа"""
    result = await scraper.open_login_page()
    return result


@app.get("/api/login/check")
async def check_login():
    """Проверить статус логина"""
    return await scraper.check_login_status()


# ============================================
# Задачи парсинга
# ============================================
class ParseFavoritesRequest(BaseModel):
    max_pages: int = 10


class ParseProductRequest(BaseModel):
    url: str


@app.post("/api/tasks/parse-favorites")
async def start_parse_favorites(req: ParseFavoritesRequest):
    """Запуск парсинга избранного"""
    async with async_session() as session:
        # Проверяем, нет ли уже запущенной задачи
        running = await session.scalar(
            select(AgentTask.id).filter(
                AgentTask.task_type == "parse_favorites",
                AgentTask.status == "running"
            )
        )
        if running:
            raise HTTPException(400, "Задача парсинга уже запущена")

        task = AgentTask(
            task_type="parse_favorites",
            status="running",
            params={"max_pages": req.max_pages},
            started_at=datetime.utcnow(),
        )
        session.add(task)
        await session.commit()
        task_id = task.id

    # Запускаем парсинг в фоне
    asyncio.create_task(_run_parse_favorites(task_id, req.max_pages))

    return {"task_id": task_id, "status": "started"}


async def _run_parse_favorites(task_id: int, max_pages: int):
    """Фоновая задача парсинга избранного"""
    try:
        async def progress_callback(data):
            await broadcast_ws({"type": "task_progress", "task_id": task_id, **data})

        products = await scraper.parse_favorites(max_pages=max_pages, callback=progress_callback)

        # Сохраняем товары в БД
        saved_count = 0
        async with async_session() as session:
            for p in products:
                existing = await session.scalar(
                    select(Product.id).filter_by(product_id=p.get("product_id", ""))
                )
                if existing:
                    # Обновляем
                    await session.execute(
                        update(Product).where(Product.product_id == p["product_id"]).values(
                            title=p.get("title"),
                            price_min=p.get("price_min"),
                            price_max=p.get("price_max"),
                            moq=p.get("moq"),
                            supplier_name=p.get("supplier_name"),
                            description=p.get("description"),
                            specifications=p.get("specifications"),
                            images=p.get("images"),
                            category=p.get("category"),
                            updated_at=datetime.utcnow(),
                        )
                    )
                else:
                    # Создаём
                    session.add(Product(
                        product_id=p.get("product_id", ""),
                        url=p.get("url", ""),
                        title=p.get("title", ""),
                        price_min=p.get("price_min"),
                        price_max=p.get("price_max"),
                        moq=p.get("moq"),
                        supplier_name=p.get("supplier_name"),
                        description=p.get("description"),
                        specifications=p.get("specifications"),
                        images=p.get("images"),
                        category=p.get("category"),
                    ))
                    saved_count += 1

            # Обновляем задачу
            await session.execute(
                update(AgentTask).where(AgentTask.id == task_id).values(
                    status="completed",
                    products_found=len(products),
                    result={"saved": saved_count, "updated": len(products) - saved_count},
                    finished_at=datetime.utcnow(),
                )
            )
            await session.commit()

        await broadcast_ws({
            "type": "task_completed",
            "task_id": task_id,
            "products_found": len(products),
        })

    except Exception as e:
        async with async_session() as session:
            await session.execute(
                update(AgentTask).where(AgentTask.id == task_id).values(
                    status="failed",
                    error=str(e),
                    finished_at=datetime.utcnow(),
                )
            )
            await session.commit()

        await broadcast_ws({
            "type": "task_failed",
            "task_id": task_id,
            "error": str(e),
        })


@app.post("/api/tasks/parse-product")
async def parse_single_product(req: ParseProductRequest):
    """Парсинг одного товара по URL"""
    result = await scraper.parse_single_product(req.url)
    if not result:
        raise HTTPException(400, "Не удалось распарсить товар")

    # Сохраняем в БД
    async with async_session() as session:
        existing = await session.scalar(
            select(Product.id).filter_by(product_id=result.get("product_id", ""))
        )
        if not existing:
            session.add(Product(
                product_id=result.get("product_id", ""),
                url=result.get("url", ""),
                title=result.get("title", ""),
                price_min=result.get("price_min"),
                price_max=result.get("price_max"),
                moq=result.get("moq"),
                supplier_name=result.get("supplier_name"),
                description=result.get("description"),
                specifications=result.get("specifications"),
                images=result.get("images"),
                category=result.get("category"),
            ))
            await session.commit()

    return result


# ============================================
# Товары
# ============================================
@app.get("/api/products")
async def get_products(
    page: int = 1,
    per_page: int = 20,
    search: Optional[str] = None,
):
    """Список товаров"""
    async with async_session() as session:
        query = select(Product).order_by(desc(Product.updated_at))

        if search:
            query = query.filter(Product.title.contains(search))

        # Подсчёт
        count_query = select(func.count(Product.id))
        if search:
            count_query = count_query.filter(Product.title.contains(search))
        total = await session.scalar(count_query)

        # Пагинация
        query = query.offset((page - 1) * per_page).limit(per_page)
        result = await session.execute(query)
        products = result.scalars().all()

        return {
            "products": [
                {
                    "id": p.id,
                    "product_id": p.product_id,
                    "url": p.url,
                    "title": p.title,
                    "price_min": p.price_min,
                    "price_max": p.price_max,
                    "moq": p.moq,
                    "supplier_name": p.supplier_name,
                    "description": p.description[:200] if p.description else None,
                    "specifications": p.specifications,
                    "images": p.images,
                    "category": p.category,
                    "updated_at": p.updated_at.isoformat() if p.updated_at else None,
                }
                for p in products
            ],
            "total": total,
            "page": page,
            "per_page": per_page,
        }


@app.get("/api/products/{product_id}")
async def get_product(product_id: int):
    """Детали товара"""
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if not product:
            raise HTTPException(404, "Товар не найден")
        return {
            "id": product.id,
            "product_id": product.product_id,
            "url": product.url,
            "title": product.title,
            "price_min": product.price_min,
            "price_max": product.price_max,
            "moq": product.moq,
            "supplier_name": product.supplier_name,
            "supplier_url": product.supplier_url,
            "description": product.description,
            "specifications": product.specifications,
            "images": product.images,
            "category": product.category,
            "created_at": product.created_at.isoformat() if product.created_at else None,
            "updated_at": product.updated_at.isoformat() if product.updated_at else None,
        }


@app.delete("/api/products/{product_id}")
async def delete_product(product_id: int):
    """Удалить товар"""
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if not product:
            raise HTTPException(404)
        await session.delete(product)
        await session.commit()
    return {"ok": True}


# ============================================
# Задачи — история
# ============================================
@app.get("/api/tasks")
async def get_tasks(limit: int = 20):
    """История задач"""
    async with async_session() as session:
        result = await session.execute(
            select(AgentTask).order_by(desc(AgentTask.created_at)).limit(limit)
        )
        tasks = result.scalars().all()
        return [
            {
                "id": t.id,
                "task_type": t.task_type,
                "status": t.status,
                "products_found": t.products_found,
                "error": t.error,
                "params": t.params,
                "result": t.result,
                "created_at": t.created_at.isoformat() if t.created_at else None,
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "finished_at": t.finished_at.isoformat() if t.finished_at else None,
            }
            for t in tasks
        ]


# ============================================
# Настройки
# ============================================
@app.get("/api/config")
async def get_config():
    """Получить настройки"""
    async with async_session() as session:
        result = await session.execute(select(AgentConfig))
        configs = result.scalars().all()
        return {c.key: c.value for c in configs}


class UpdateConfigRequest(BaseModel):
    configs: dict


@app.put("/api/config")
async def update_config(req: UpdateConfigRequest):
    """Обновить настройки"""
    async with async_session() as session:
        for key, value in req.configs.items():
            existing = await session.scalar(
                select(AgentConfig).filter_by(key=key)
            )
            if existing:
                existing.value = str(value)
            else:
                session.add(AgentConfig(key=key, value=str(value)))
        await session.commit()

    # Обновляем настройки скрапера
    scraper.delay_min = float(req.configs.get("delay_min", scraper.delay_min))
    scraper.delay_max = float(req.configs.get("delay_max", scraper.delay_max))

    return {"ok": True}


# ============================================
# Расписание (для интеграции с n8n)
# ============================================
@app.get("/api/schedules")
async def get_schedules():
    """Список запланированных задач"""
    async with async_session() as session:
        result = await session.execute(
            select(ScheduleJob).order_by(desc(ScheduleJob.created_at))
        )
        jobs = result.scalars().all()
        return [
            {
                "id": j.id,
                "name": j.name,
                "task_type": j.task_type,
                "cron_expression": j.cron_expression,
                "is_active": j.is_active,
                "last_run": j.last_run.isoformat() if j.last_run else None,
                "next_run": j.next_run.isoformat() if j.next_run else None,
                "params": j.params,
            }
            for j in jobs
        ]


class CreateScheduleRequest(BaseModel):
    name: str
    task_type: str = "parse_favorites"
    cron_expression: str = "0 */6 * * *"
    params: Optional[dict] = None


@app.post("/api/schedules")
async def create_schedule(req: CreateScheduleRequest):
    """Создать расписание"""
    async with async_session() as session:
        job = ScheduleJob(
            name=req.name,
            task_type=req.task_type,
            cron_expression=req.cron_expression,
            params=req.params or {},
        )
        session.add(job)
        await session.commit()
        return {"id": job.id, "status": "created"}


@app.delete("/api/schedules/{schedule_id}")
async def delete_schedule(schedule_id: int):
    """Удалить расписание"""
    async with async_session() as session:
        job = await session.get(ScheduleJob, schedule_id)
        if not job:
            raise HTTPException(404)
        await session.delete(job)
        await session.commit()
    return {"ok": True}


# ============================================
# Webhook для n8n
# ============================================
@app.post("/api/webhook/n8n/trigger")
async def n8n_trigger(body: dict = {}):
    """
    Webhook для n8n — вызывает парсинг
    n8n отправляет POST сюда по расписанию
    """
    task_type = body.get("task_type", "parse_favorites")
    params = body.get("params", {})

    if task_type == "parse_favorites":
        max_pages = params.get("max_pages", 10)
        async with async_session() as session:
            task = AgentTask(
                task_type="parse_favorites",
                status="running",
                params={"max_pages": max_pages},
                started_at=datetime.utcnow(),
            )
            session.add(task)
            await session.commit()
            task_id = task.id

        asyncio.create_task(_run_parse_favorites(task_id, max_pages))
        return {"task_id": task_id, "status": "started"}

    elif task_type == "parse_product":
        url = params.get("url")
        if not url:
            raise HTTPException(400, "URL обязателен")
        result = await scraper.parse_single_product(url)
        return result or {"error": "Не удалось распарсить"}

    raise HTTPException(400, f"Неизвестный тип задачи: {task_type}")


@app.get("/api/webhook/n8n/products")
async def n8n_get_products(limit: int = 100, updated_after: Optional[str] = None):
    """
    Webhook для n8n — получить товары
    n8n может периодически забирать новые товары
    """
    async with async_session() as session:
        query = select(Product).order_by(desc(Product.updated_at)).limit(limit)
        if updated_after:
            try:
                dt = datetime.fromisoformat(updated_after)
                query = query.filter(Product.updated_at > dt)
            except ValueError:
                pass
        result = await session.execute(query)
        products = result.scalars().all()
        return [
            {
                "product_id": p.product_id,
                "url": p.url,
                "title": p.title,
                "price_min": p.price_min,
                "price_max": p.price_max,
                "moq": p.moq,
                "supplier_name": p.supplier_name,
                "description": p.description,
                "specifications": p.specifications,
                "images": p.images,
                "category": p.category,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            }
            for p in products
        ]


# ============================================
# Экспорт
# ============================================
@app.get("/api/export/json")
async def export_json():
    """Экспорт всех товаров в JSON"""
    async with async_session() as session:
        result = await session.execute(select(Product))
        products = result.scalars().all()
        data = [
            {
                "product_id": p.product_id,
                "url": p.url,
                "title": p.title,
                "price_min": p.price_min,
                "price_max": p.price_max,
                "moq": p.moq,
                "supplier_name": p.supplier_name,
                "description": p.description,
                "specifications": p.specifications,
                "images": p.images,
                "category": p.category,
            }
            for p in products
        ]
        return JSONResponse(content=data)
