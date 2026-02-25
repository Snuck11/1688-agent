"""
Парсер 1688.com с использованием Playwright + Stealth
Использует persistent context для сохранения сессии
"""
import asyncio
import json
import os
import random
import re
from datetime import datetime
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page
from playwright_stealth import stealth_async

BROWSER_PROFILE_PATH = os.getenv("BROWSER_PROFILE_PATH", "/browser-profile")


class Scraper1688:
    def __init__(self):
        self.playwright = None
        self.browser: Optional[BrowserContext] = None
        self.delay_min = 2
        self.delay_max = 5
        self.headless = True
        self._is_running = False

    async def start(self, headless: bool = True):
        """Запуск браузера с persistent context"""
        if self.browser:
            return

        self.headless = headless
        self.playwright = await async_playwright().start()

        # Persistent context = куки и сессия сохраняются между запусками
        self.browser = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=BROWSER_PROFILE_PATH,
            headless=headless,
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
            ignore_default_args=["--enable-automation"],
        )

        # Применяем stealth к каждой новой странице
        self.browser.on("page", lambda page: asyncio.create_task(stealth_async(page)))

    async def stop(self):
        """Остановка браузера"""
        if self.browser:
            await self.browser.close()
            self.browser = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None

    async def _random_delay(self, min_s=None, max_s=None):
        """Случайная задержка для имитации человека"""
        min_s = min_s or self.delay_min
        max_s = max_s or self.delay_max
        delay = random.uniform(min_s, max_s)
        await asyncio.sleep(delay)

    async def _human_scroll(self, page: Page):
        """Прокрутка страницы как человек"""
        for _ in range(random.randint(2, 5)):
            scroll_amount = random.randint(300, 800)
            await page.mouse.wheel(0, scroll_amount)
            await asyncio.sleep(random.uniform(0.3, 1.0))

    async def check_login_status(self) -> dict:
        """Проверка залогинены ли мы на 1688"""
        if not self.browser:
            await self.start()

        page = await self.browser.new_page()
        await stealth_async(page)

        try:
            await page.goto("https://www.1688.com", wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1, 3)

            # Проверяем наличие элементов залогиненного пользователя
            logged_in = False
            username = None

            # Ищем признаки логина
            selectors = [
                ".sm-widget-myalibaba",
                ".login-info .name",
                "[class*='member-name']",
                ".user-name",
                "#J_MyAlibaba",
            ]

            for selector in selectors:
                try:
                    el = await page.query_selector(selector)
                    if el:
                        logged_in = True
                        text = await el.inner_text()
                        if text.strip():
                            username = text.strip()
                        break
                except Exception:
                    continue

            # Альтернативная проверка через куки
            cookies = await self.browser.cookies()
            for cookie in cookies:
                if cookie.get("name") in ["login_id", "munb", "cna"] and cookie.get("domain", "").endswith("1688.com"):
                    logged_in = True
                    break

            return {
                "logged_in": logged_in,
                "username": username,
                "cookies_count": len([c for c in cookies if "1688" in c.get("domain", "")]),
            }
        except Exception as e:
            return {"logged_in": False, "error": str(e)}
        finally:
            await page.close()

    async def open_login_page(self) -> dict:
        """Открывает страницу логина (для ручного входа через noVNC)"""
        if not self.browser:
            await self.start(headless=False)

        page = await self.browser.new_page()
        await stealth_async(page)

        try:
            await page.goto(
                "https://login.1688.com/member/signin.htm",
                wait_until="domcontentloaded",
                timeout=30000,
            )
            return {"status": "ok", "message": "Страница логина открыта. Войдите вручную через noVNC."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def parse_favorites(self, max_pages: int = 10, callback=None) -> list:
        """
        Парсинг товаров из избранного.
        callback(progress_data) — для отправки прогресса
        """
        if not self.browser:
            await self.start()

        page = await self.browser.new_page()
        await stealth_async(page)
        products = []

        try:
            # Переходим на страницу избранного
            await page.goto(
                "https://favorite.1688.com/collect/list.htm",
                wait_until="domcontentloaded",
                timeout=30000,
            )
            await self._random_delay(2, 4)
            await self._human_scroll(page)

            current_page = 1
            while current_page <= max_pages:
                if callback:
                    await callback({
                        "status": "running",
                        "current_page": current_page,
                        "products_found": len(products),
                    })

                # Собираем ссылки на товары со страницы
                product_links = await page.eval_on_selector_all(
                    'a[href*="detail.1688.com"], a[href*="offer"][href*="1688.com"]',
                    """elements => elements.map(el => ({
                        url: el.href,
                        title: el.textContent?.trim() || el.getAttribute('title') || ''
                    })).filter(item => item.url.includes('offer'))"""
                )

                # Убираем дубликаты
                seen_urls = {p.get("url") for p in products}
                new_links = [
                    link for link in product_links
                    if link["url"] not in seen_urls
                ]

                # Парсим каждый товар
                for i, link in enumerate(new_links):
                    try:
                        product = await self._parse_product_page(link["url"])
                        if product:
                            products.append(product)
                            if callback:
                                await callback({
                                    "status": "running",
                                    "current_page": current_page,
                                    "products_found": len(products),
                                    "current_product": product.get("title", "")[:50],
                                })
                    except Exception as e:
                        print(f"Ошибка парсинга {link['url']}: {e}")

                    await self._random_delay()

                # Пробуем перейти на следующую страницу
                next_btn = await page.query_selector(
                    'a.fui-next, .pagination-next, [class*="next"]'
                )
                if next_btn:
                    await next_btn.click()
                    await self._random_delay(2, 4)
                    await self._human_scroll(page)
                    current_page += 1
                else:
                    break  # Больше страниц нет

        except Exception as e:
            print(f"Ошибка парсинга избранного: {e}")
        finally:
            await page.close()

        return products

    async def _parse_product_page(self, url: str) -> Optional[dict]:
        """Парсинг одной страницы товара"""
        page = await self.browser.new_page()
        await stealth_async(page)

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await self._random_delay(1, 3)
            await self._human_scroll(page)

            # Извлекаем ID товара из URL
            product_id_match = re.search(r'offer/(\d+)', url)
            product_id = product_id_match.group(1) if product_id_match else url

            # Извлекаем данные через JavaScript
            data = await page.evaluate("""() => {
                const result = {
                    title: '',
                    price_min: null,
                    price_max: null,
                    moq: null,
                    supplier_name: '',
                    images: [],
                    specifications: {},
                    description: '',
                    category: ''
                };

                // Заголовок
                const titleEl = document.querySelector(
                    '.title-text, [class*="title"] h1, .mod-detail-title h1, h1[class*="Title"]'
                );
                if (titleEl) result.title = titleEl.textContent.trim();

                // Цена
                const priceEl = document.querySelector(
                    '.price-text, [class*="price"] em, .mod-detail-price .value, [class*="Price"]'
                );
                if (priceEl) {
                    const priceText = priceEl.textContent.replace(/[^0-9.-]/g, '');
                    const prices = priceText.match(/[\d.]+/g);
                    if (prices) {
                        result.price_min = parseFloat(prices[0]);
                        result.price_max = prices.length > 1 ? parseFloat(prices[1]) : result.price_min;
                    }
                }

                // MOQ
                const moqEl = document.querySelector(
                    '[class*="moq"], [class*="amount"], .unit-text'
                );
                if (moqEl) {
                    const moqMatch = moqEl.textContent.match(/(\d+)/);
                    if (moqMatch) result.moq = parseInt(moqMatch[1]);
                }

                // Поставщик
                const supplierEl = document.querySelector(
                    '.company-name a, [class*="company"] a, [class*="shop-name"]'
                );
                if (supplierEl) result.supplier_name = supplierEl.textContent.trim();

                // Изображения
                const imgEls = document.querySelectorAll(
                    '.detail-gallery img, [class*="gallery"] img, .tab-content img, .main-img img'
                );
                imgEls.forEach(img => {
                    const src = img.src || img.getAttribute('data-src') || img.getAttribute('data-lazy-src');
                    if (src && !src.includes('data:image') && !src.includes('placeholder')) {
                        // Получаем оригинальное изображение
                        const fullSrc = src.replace(/_\d+x\d+\./, '.').replace(/\.\d+x\d+\./, '.');
                        result.images.push(fullSrc);
                    }
                });

                // Характеристики
                const specRows = document.querySelectorAll(
                    '.obj-leading tr, [class*="attribute"] tr, .detail-attributes tr, [class*="spec"] tr'
                );
                specRows.forEach(row => {
                    const cells = row.querySelectorAll('td, th');
                    if (cells.length >= 2) {
                        const key = cells[0].textContent.trim().replace(/[:：]$/, '');
                        const val = cells[1].textContent.trim();
                        if (key && val) result.specifications[key] = val;
                    }
                });

                // Описание
                const descEl = document.querySelector(
                    '.mod-detail-description, [class*="description"], #J_DetailSection'
                );
                if (descEl) result.description = descEl.textContent.trim().substring(0, 2000);

                // Категория
                const breadcrumbs = document.querySelectorAll(
                    '.breadcrumb a, [class*="breadcrumb"] a'
                );
                const cats = Array.from(breadcrumbs).map(a => a.textContent.trim()).filter(Boolean);
                result.category = cats.join(' > ');

                return result;
            }""")

            data["url"] = url
            data["product_id"] = product_id
            data["images"] = list(set(data.get("images", [])))[:20]  # Убираем дубли, макс 20

            return data

        except Exception as e:
            print(f"Ошибка парсинга страницы {url}: {e}")
            return None
        finally:
            await page.close()

    async def parse_single_product(self, url: str) -> Optional[dict]:
        """Публичный метод для парсинга одного товара"""
        if not self.browser:
            await self.start()
        return await self._parse_product_page(url)


# Singleton экземпляр
scraper = Scraper1688()
