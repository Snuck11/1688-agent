"""
Модели базы данных SQLite
"""
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Boolean, JSON
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/products.db")
# aiosqlite требует формат sqlite+aiosqlite:///
ASYNC_DATABASE_URL = DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")

engine = create_async_engine(ASYNC_DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()


class Product(Base):
    """Товар с 1688"""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(100), unique=True, index=True)  # ID товара на 1688
    url = Column(Text)
    title = Column(Text)
    price_min = Column(Float, nullable=True)
    price_max = Column(Float, nullable=True)
    price_unit = Column(String(20), default="CNY")
    moq = Column(Integer, nullable=True)  # Минимальный заказ
    supplier_name = Column(String(500), nullable=True)
    supplier_url = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    specifications = Column(JSON, nullable=True)  # {"Материал": "хлопок", ...}
    images = Column(JSON, nullable=True)  # ["url1", "url2", ...]
    category = Column(String(500), nullable=True)
    raw_html = Column(Text, nullable=True)  # Сырой HTML для дебага
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AgentTask(Base):
    """Задачи агента"""
    __tablename__ = "agent_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_type = Column(String(50))  # "parse_favorites", "parse_product", "parse_search"
    status = Column(String(20), default="pending")  # pending, running, completed, failed
    params = Column(JSON, nullable=True)  # Параметры задачи
    result = Column(JSON, nullable=True)  # Результат
    error = Column(Text, nullable=True)
    products_found = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)


class AgentConfig(Base):
    """Настройки агента"""
    __tablename__ = "agent_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(100), unique=True)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ScheduleJob(Base):
    """Расписание задач (для n8n интеграции)"""
    __tablename__ = "schedule_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200))
    task_type = Column(String(50))
    cron_expression = Column(String(100), nullable=True)  # "0 */6 * * *"
    is_active = Column(Boolean, default=True)
    last_run = Column(DateTime, nullable=True)
    next_run = Column(DateTime, nullable=True)
    params = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


async def init_db():
    """Инициализация БД"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Устанавливаем настройки по умолчанию
    async with async_session() as session:
        from sqlalchemy import select
        result = await session.execute(select(AgentConfig).filter_by(key="delay_min"))
        if not result.scalar_one_or_none():
            defaults = [
                AgentConfig(key="delay_min", value="2"),
                AgentConfig(key="delay_max", value="5"),
                AgentConfig(key="max_pages", value="10"),
                AgentConfig(key="download_images", value="true"),
                AgentConfig(key="headless", value="true"),
                AgentConfig(key="viewport_width", value="1920"),
                AgentConfig(key="viewport_height", value="1080"),
            ]
            session.add_all(defaults)
            await session.commit()
