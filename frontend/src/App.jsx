import { useState, useEffect, useRef, useCallback } from 'react'

const API = '/api'

// ============================================
// API Helper
// ============================================
async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Ошибка API')
  }
  return res.json()
}

// ============================================
// Компоненты
// ============================================
function StatusBadge({ ok, label }) {
  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-medium ${
      ok ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'
    }`}>
      <span className={`w-2 h-2 rounded-full ${ok ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'}`} />
      {label}
    </span>
  )
}

function Card({ title, children, className = '' }) {
  return (
    <div className={`bg-slate-800/50 backdrop-blur border border-slate-700/50 rounded-2xl p-6 ${className}`}>
      {title && <h3 className="text-lg font-semibold mb-4 text-slate-200">{title}</h3>}
      {children}
    </div>
  )
}

function Button({ onClick, children, variant = 'primary', disabled = false, className = '' }) {
  const styles = {
    primary: 'bg-blue-600 hover:bg-blue-500 text-white',
    success: 'bg-emerald-600 hover:bg-emerald-500 text-white',
    danger: 'bg-red-600 hover:bg-red-500 text-white',
    ghost: 'bg-slate-700/50 hover:bg-slate-600/50 text-slate-300',
  }
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`px-4 py-2 rounded-xl font-medium transition-all duration-200 
        disabled:opacity-40 disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    >
      {children}
    </button>
  )
}

// ============================================
// Вкладка: Дашборд
// ============================================
function DashboardTab({ status, onRefresh }) {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <div className="text-center">
            <div className="text-3xl font-bold text-blue-400">{status?.products_count || 0}</div>
            <div className="text-slate-400 mt-1">Товаров в базе</div>
          </div>
        </Card>
        <Card>
          <div className="text-center">
            <div className="text-3xl font-bold text-emerald-400">{status?.active_tasks || 0}</div>
            <div className="text-slate-400 mt-1">Активных задач</div>
          </div>
        </Card>
        <Card>
          <div className="text-center">
            <StatusBadge
              ok={status?.login?.logged_in}
              label={status?.login?.logged_in ? 'Залогинен' : 'Не залогинен'}
            />
            <div className="text-slate-400 mt-2 text-sm">
              Куки 1688: {status?.login?.cookies_count || 0}
            </div>
          </div>
        </Card>
      </div>

      <Card title="Быстрые действия">
        <div className="flex flex-wrap gap-3">
          <Button onClick={onRefresh} variant="ghost">🔄 Обновить статус</Button>
        </div>
      </Card>
    </div>
  )
}

// ============================================
// Вкладка: Логин
// ============================================
function LoginTab({ status }) {
  const [loginStatus, setLoginStatus] = useState(null)
  const [loading, setLoading] = useState(false)

  const checkLogin = async () => {
    setLoading(true)
    try {
      const res = await api('/login/check')
      setLoginStatus(res)
    } catch (e) {
      setLoginStatus({ error: e.message })
    }
    setLoading(false)
  }

  const startLogin = async () => {
    setLoading(true)
    try {
      await api('/login/start', { method: 'POST' })
      alert('Страница логина открыта! Перейдите в noVNC (порт 8102) и залогиньтесь вручную.')
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
    setLoading(false)
  }

  return (
    <div className="space-y-6">
      <Card title="🔐 Авторизация на 1688.com">
        <div className="space-y-4">
          <div className="bg-slate-900/50 rounded-xl p-4 border border-slate-600/30">
            <h4 className="font-medium text-amber-400 mb-2">📋 Инструкция по логину</h4>
            <ol className="list-decimal list-inside space-y-2 text-slate-300 text-sm">
              <li>Нажмите кнопку <strong>"Открыть страницу логина"</strong> ниже</li>
              <li>Откройте noVNC в новом окне: <a href={`http://${window.location.hostname}:8102`} target="_blank" className="text-blue-400 underline">http://{window.location.hostname}:8102</a></li>
              <li>В noVNC появится браузер со страницей логина 1688</li>
              <li>Залогиньтесь своим аккаунтом (пройдите капчу если надо)</li>
              <li>Вернитесь сюда и нажмите <strong>"Проверить логин"</strong></li>
            </ol>
          </div>

          <div className="flex flex-wrap gap-3">
            <Button onClick={startLogin} disabled={loading} variant="primary">
              {loading ? '⏳ ...' : '🔓 Открыть страницу логина'}
            </Button>
            <Button onClick={checkLogin} disabled={loading} variant="success">
              {loading ? '⏳ ...' : '✅ Проверить логин'}
            </Button>
          </div>

          {loginStatus && (
            <div className={`mt-4 p-4 rounded-xl border ${
              loginStatus.logged_in
                ? 'bg-emerald-500/10 border-emerald-500/30'
                : 'bg-red-500/10 border-red-500/30'
            }`}>
              {loginStatus.logged_in ? (
                <div>
                  <span className="text-emerald-400 font-medium">✅ Вы залогинены!</span>
                  {loginStatus.username && (
                    <span className="ml-2 text-slate-300">({loginStatus.username})</span>
                  )}
                </div>
              ) : (
                <span className="text-red-400">❌ Не залогинены. {loginStatus.error || ''}</span>
              )}
            </div>
          )}
        </div>
      </Card>

      <Card title="💡 Как это работает">
        <p className="text-slate-400 text-sm leading-relaxed">
          Мы используем <strong className="text-slate-300">persistent browser context</strong> — 
          это означает, что после того как вы залогинитесь один раз, все куки и сессия 
          сохраняются на диске. При следующих запусках парсера он использует ту же сессию, 
          и 1688 видит "того же пользователя". Капча не появляется, потому что для сайта 
          это выглядит как обычный повторный визит.
        </p>
      </Card>
    </div>
  )
}

// ============================================
// Вкладка: Парсинг
// ============================================
function ParsingTab() {
  const [maxPages, setMaxPages] = useState(10)
  const [productUrl, setProductUrl] = useState('')
  const [running, setRunning] = useState(false)
  const [progress, setProgress] = useState(null)
  const [tasks, setTasks] = useState([])

  const loadTasks = async () => {
    try {
      const data = await api('/tasks?limit=10')
      setTasks(data)
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => { loadTasks() }, [])

  // WebSocket для прогресса
  useEffect(() => {
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${wsProto}//${window.location.host}/ws`)

    ws.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.type === 'task_progress') {
        setProgress(data)
      } else if (data.type === 'task_completed' || data.type === 'task_failed') {
        setRunning(false)
        setProgress(null)
        loadTasks()
      }
    }

    return () => ws.close()
  }, [])

  const startFavorites = async () => {
    setRunning(true)
    try {
      await api('/tasks/parse-favorites', {
        method: 'POST',
        body: JSON.stringify({ max_pages: maxPages }),
      })
    } catch (e) {
      alert('Ошибка: ' + e.message)
      setRunning(false)
    }
  }

  const parseProduct = async () => {
    if (!productUrl) return
    setRunning(true)
    try {
      const result = await api('/tasks/parse-product', {
        method: 'POST',
        body: JSON.stringify({ url: productUrl }),
      })
      alert(`Товар распарсен: ${result.title || 'Без названия'}`)
      setProductUrl('')
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
    setRunning(false)
  }

  const statusColors = {
    completed: 'text-emerald-400',
    running: 'text-blue-400',
    failed: 'text-red-400',
    pending: 'text-slate-400',
  }

  return (
    <div className="space-y-6">
      <Card title="📦 Парсинг избранного">
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            <label className="text-slate-400 text-sm">Макс. страниц:</label>
            <input
              type="number"
              value={maxPages}
              onChange={(e) => setMaxPages(parseInt(e.target.value) || 1)}
              min="1"
              max="50"
              className="w-20 bg-slate-900/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm"
            />
            <Button onClick={startFavorites} disabled={running}>
              {running ? '⏳ Парсинг...' : '🚀 Запустить парсинг'}
            </Button>
          </div>

          {progress && (
            <div className="bg-blue-500/10 border border-blue-500/30 rounded-xl p-4">
              <div className="flex items-center justify-between">
                <span className="text-blue-400">Страница {progress.current_page}</span>
                <span className="text-slate-300">Найдено: {progress.products_found}</span>
              </div>
              {progress.current_product && (
                <div className="text-slate-400 text-sm mt-1 truncate">
                  📋 {progress.current_product}
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      <Card title="🔗 Парсинг одного товара">
        <div className="flex gap-3">
          <input
            type="text"
            value={productUrl}
            onChange={(e) => setProductUrl(e.target.value)}
            placeholder="https://detail.1688.com/offer/..."
            className="flex-1 bg-slate-900/50 border border-slate-600/50 rounded-xl px-4 py-2 text-sm"
          />
          <Button onClick={parseProduct} disabled={running || !productUrl}>
            📥 Парсить
          </Button>
        </div>
      </Card>

      <Card title="📋 История задач">
        {tasks.length === 0 ? (
          <p className="text-slate-500 text-sm">Задач пока нет</p>
        ) : (
          <div className="space-y-2">
            {tasks.map((task) => (
              <div key={task.id} className="flex items-center justify-between bg-slate-900/30 rounded-xl p-3">
                <div>
                  <span className="text-slate-300 text-sm">{task.task_type}</span>
                  <span className={`ml-3 text-sm font-medium ${statusColors[task.status]}`}>
                    {task.status}
                  </span>
                </div>
                <div className="text-sm text-slate-500">
                  {task.products_found > 0 && `${task.products_found} товаров`}
                  {task.error && <span className="text-red-400 ml-2" title={task.error}>⚠️</span>}
                </div>
              </div>
            ))}
          </div>
        )}
        <Button onClick={loadTasks} variant="ghost" className="mt-3">
          🔄 Обновить
        </Button>
      </Card>
    </div>
  )
}

// ============================================
// Вкладка: Товары
// ============================================
function ProductsTab() {
  const [products, setProducts] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(null)

  const loadProducts = async () => {
    try {
      const data = await api(`/products?page=${page}&per_page=20&search=${encodeURIComponent(search)}`)
      setProducts(data.products)
      setTotal(data.total)
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => { loadProducts() }, [page, search])

  const deleteProduct = async (id) => {
    if (!confirm('Удалить товар?')) return
    try {
      await api(`/products/${id}`, { method: 'DELETE' })
      loadProducts()
      if (selected?.id === id) setSelected(null)
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
  }

  const loadDetails = async (id) => {
    try {
      const data = await api(`/products/${id}`)
      setSelected(data)
    } catch (e) {
      console.error(e)
    }
  }

  return (
    <div className="space-y-6">
      {/* Поиск */}
      <div className="flex gap-3">
        <input
          type="text"
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1) }}
          placeholder="🔍 Поиск товаров..."
          className="flex-1 bg-slate-800/50 border border-slate-700/50 rounded-xl px-4 py-3"
        />
        <Button onClick={loadProducts} variant="ghost">Найти</Button>
      </div>

      <div className="text-slate-400 text-sm">Всего: {total} товаров</div>

      {/* Детали выбранного товара */}
      {selected && (
        <Card className="border-blue-500/30">
          <div className="flex justify-between items-start mb-4">
            <h3 className="text-lg font-semibold text-slate-200 pr-4">{selected.title}</h3>
            <button onClick={() => setSelected(null)} className="text-slate-500 hover:text-white text-xl">✕</button>
          </div>

          {/* Изображения */}
          {selected.images?.length > 0 && (
            <div className="flex gap-2 overflow-x-auto pb-3 mb-4">
              {selected.images.slice(0, 8).map((img, i) => (
                <img
                  key={i}
                  src={img}
                  alt=""
                  className="w-24 h-24 object-cover rounded-lg flex-shrink-0 border border-slate-600/30"
                  onError={(e) => { e.target.style.display = 'none' }}
                />
              ))}
            </div>
          )}

          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <span className="text-slate-500">Цена:</span>
              <span className="ml-2 text-amber-400 font-medium">
                ¥{selected.price_min}{selected.price_max !== selected.price_min ? ` — ¥${selected.price_max}` : ''}
              </span>
            </div>
            <div>
              <span className="text-slate-500">MOQ:</span>
              <span className="ml-2">{selected.moq || '—'}</span>
            </div>
            <div>
              <span className="text-slate-500">Поставщик:</span>
              <span className="ml-2">{selected.supplier_name || '—'}</span>
            </div>
            <div>
              <span className="text-slate-500">Категория:</span>
              <span className="ml-2 text-xs">{selected.category || '—'}</span>
            </div>
          </div>

          {/* Характеристики */}
          {selected.specifications && Object.keys(selected.specifications).length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-medium text-slate-400 mb-2">Характеристики:</h4>
              <div className="grid grid-cols-2 gap-1 text-xs">
                {Object.entries(selected.specifications).map(([k, v]) => (
                  <div key={k} className="flex">
                    <span className="text-slate-500 mr-1">{k}:</span>
                    <span className="text-slate-300">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Описание */}
          {selected.description && (
            <div className="mt-4">
              <h4 className="text-sm font-medium text-slate-400 mb-2">Описание:</h4>
              <p className="text-xs text-slate-300 max-h-32 overflow-y-auto whitespace-pre-wrap">
                {selected.description}
              </p>
            </div>
          )}

          <a
            href={selected.url}
            target="_blank"
            className="inline-block mt-4 text-blue-400 text-sm hover:underline"
          >
            🔗 Открыть на 1688.com →
          </a>
        </Card>
      )}

      {/* Список товаров */}
      <div className="space-y-2">
        {products.map((p) => (
          <div
            key={p.id}
            className="flex items-center gap-4 bg-slate-800/30 hover:bg-slate-700/30 
              rounded-xl p-3 cursor-pointer transition-colors border border-transparent hover:border-slate-600/30"
            onClick={() => loadDetails(p.id)}
          >
            {p.images?.[0] ? (
              <img src={p.images[0]} alt="" className="w-14 h-14 object-cover rounded-lg flex-shrink-0"
                onError={(e) => { e.target.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56"><rect width="56" height="56" fill="%23334155"/><text x="50%" y="50%" dominant-baseline="central" text-anchor="middle" fill="%2394a3b8" font-size="20">📦</text></svg>' }}
              />
            ) : (
              <div className="w-14 h-14 bg-slate-700/50 rounded-lg flex items-center justify-center text-xl flex-shrink-0">📦</div>
            )}
            <div className="flex-1 min-w-0">
              <div className="text-sm text-slate-200 truncate">{p.title || 'Без названия'}</div>
              <div className="text-xs text-slate-500 mt-0.5">
                {p.price_min && <span className="text-amber-400">¥{p.price_min}</span>}
                {p.supplier_name && <span className="ml-3">{p.supplier_name}</span>}
              </div>
            </div>
            <button
              onClick={(e) => { e.stopPropagation(); deleteProduct(p.id) }}
              className="text-slate-600 hover:text-red-400 p-1"
            >🗑️</button>
          </div>
        ))}
      </div>

      {/* Пагинация */}
      {total > 20 && (
        <div className="flex items-center justify-center gap-3">
          <Button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} variant="ghost">
            ← Назад
          </Button>
          <span className="text-slate-400 text-sm">
            Стр. {page} из {Math.ceil(total / 20)}
          </span>
          <Button onClick={() => setPage(p => p + 1)} disabled={page * 20 >= total} variant="ghost">
            Вперёд →
          </Button>
        </div>
      )}
    </div>
  )
}

// ============================================
// Вкладка: Настройки
// ============================================
function SettingsTab() {
  const [config, setConfig] = useState({})
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    api('/config').then(setConfig).catch(console.error)
  }, [])

  const saveConfig = async () => {
    try {
      await api('/config', {
        method: 'PUT',
        body: JSON.stringify({ configs: config }),
      })
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
  }

  const fields = [
    { key: 'delay_min', label: 'Мин. задержка (сек)', type: 'number' },
    { key: 'delay_max', label: 'Макс. задержка (сек)', type: 'number' },
    { key: 'max_pages', label: 'Макс. страниц по умолчанию', type: 'number' },
    { key: 'download_images', label: 'Скачивать изображения', type: 'select', options: ['true', 'false'] },
    { key: 'viewport_width', label: 'Ширина окна', type: 'number' },
    { key: 'viewport_height', label: 'Высота окна', type: 'number' },
  ]

  return (
    <div className="space-y-6">
      <Card title="⚙️ Настройки агента">
        <div className="space-y-4">
          {fields.map((field) => (
            <div key={field.key} className="flex items-center gap-4">
              <label className="text-slate-400 text-sm w-56">{field.label}:</label>
              {field.type === 'select' ? (
                <select
                  value={config[field.key] || ''}
                  onChange={(e) => setConfig({ ...config, [field.key]: e.target.value })}
                  className="bg-slate-900/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm"
                >
                  {field.options.map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input
                  type={field.type}
                  value={config[field.key] || ''}
                  onChange={(e) => setConfig({ ...config, [field.key]: e.target.value })}
                  className="bg-slate-900/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm w-32"
                />
              )}
            </div>
          ))}

          <div className="flex items-center gap-3 pt-4">
            <Button onClick={saveConfig}>💾 Сохранить</Button>
            {saved && <span className="text-emerald-400 text-sm">✅ Сохранено!</span>}
          </div>
        </div>
      </Card>

      <Card title="📡 Экспорт данных">
        <div className="flex gap-3">
          <a href="/api/export/json" target="_blank">
            <Button variant="ghost">📄 Скачать JSON</Button>
          </a>
        </div>
      </Card>
    </div>
  )
}

// ============================================
// Вкладка: n8n Интеграция
// ============================================
function N8nTab() {
  const [schedules, setSchedules] = useState([])
  const [newName, setNewName] = useState('')
  const [newCron, setNewCron] = useState('0 */6 * * *')

  useEffect(() => {
    api('/schedules').then(setSchedules).catch(console.error)
  }, [])

  const createSchedule = async () => {
    if (!newName) return
    try {
      await api('/schedules', {
        method: 'POST',
        body: JSON.stringify({
          name: newName,
          task_type: 'parse_favorites',
          cron_expression: newCron,
        }),
      })
      setNewName('')
      const data = await api('/schedules')
      setSchedules(data)
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
  }

  const deleteSchedule = async (id) => {
    try {
      await api(`/schedules/${id}`, { method: 'DELETE' })
      setSchedules(schedules.filter(s => s.id !== id))
    } catch (e) {
      alert('Ошибка: ' + e.message)
    }
  }

  const baseUrl = `http://${window.location.hostname}:8100`

  return (
    <div className="space-y-6">
      <Card title="🔗 Интеграция с n8n">
        <div className="space-y-4">
          <div className="bg-slate-900/50 rounded-xl p-4 border border-slate-600/30">
            <h4 className="font-medium text-amber-400 mb-3">📋 Как подключить к n8n</h4>
            <ol className="list-decimal list-inside space-y-3 text-slate-300 text-sm">
              <li>
                Откройте n8n и создайте новый workflow
              </li>
              <li>
                Добавьте <strong>Schedule Trigger</strong> — настройте расписание (например, каждые 6 часов)
              </li>
              <li>
                Добавьте <strong>HTTP Request</strong> ноду:
                <div className="bg-slate-800 rounded-lg p-3 mt-2 font-mono text-xs">
                  <div><span className="text-slate-500">Метод:</span> POST</div>
                  <div><span className="text-slate-500">URL:</span> <span className="text-blue-400">{baseUrl}/api/webhook/n8n/trigger</span></div>
                  <div><span className="text-slate-500">Body (JSON):</span></div>
                  <pre className="text-emerald-400 mt-1">{`{
  "task_type": "parse_favorites",
  "params": { "max_pages": 10 }
}`}</pre>
                </div>
              </li>
              <li>
                Для получения результатов добавьте ещё одну <strong>HTTP Request</strong>:
                <div className="bg-slate-800 rounded-lg p-3 mt-2 font-mono text-xs">
                  <div><span className="text-slate-500">Метод:</span> GET</div>
                  <div><span className="text-slate-500">URL:</span> <span className="text-blue-400">{baseUrl}/api/webhook/n8n/products?limit=50</span></div>
                </div>
              </li>
            </ol>
          </div>

          <div className="bg-slate-900/50 rounded-xl p-4 border border-slate-600/30">
            <h4 className="font-medium text-slate-300 mb-2">📡 Доступные эндпоинты</h4>
            <div className="space-y-2 text-xs font-mono">
              <div className="flex gap-2">
                <span className="text-emerald-400 w-12">POST</span>
                <span className="text-slate-300">/api/webhook/n8n/trigger</span>
                <span className="text-slate-500">— Запуск парсинга</span>
              </div>
              <div className="flex gap-2">
                <span className="text-blue-400 w-12">GET</span>
                <span className="text-slate-300">/api/webhook/n8n/products</span>
                <span className="text-slate-500">— Получить товары</span>
              </div>
              <div className="flex gap-2">
                <span className="text-blue-400 w-12">GET</span>
                <span className="text-slate-300">/api/export/json</span>
                <span className="text-slate-500">— Экспорт всех товаров</span>
              </div>
            </div>
          </div>
        </div>
      </Card>

      <Card title="📅 Расписание задач">
        <div className="space-y-4">
          <div className="flex gap-3">
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Название задачи..."
              className="flex-1 bg-slate-900/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm"
            />
            <input
              type="text"
              value={newCron}
              onChange={(e) => setNewCron(e.target.value)}
              placeholder="Cron..."
              className="w-40 bg-slate-900/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm font-mono"
            />
            <Button onClick={createSchedule} disabled={!newName}>➕ Добавить</Button>
          </div>

          <div className="text-xs text-slate-500">
            Примеры cron: <code>0 */6 * * *</code> (каждые 6ч), <code>0 9 * * 1</code> (пн 9:00), <code>0 */2 * * *</code> (каждые 2ч)
          </div>

          {schedules.length > 0 && (
            <div className="space-y-2">
              {schedules.map((s) => (
                <div key={s.id} className="flex items-center justify-between bg-slate-900/30 rounded-xl p-3">
                  <div>
                    <span className="text-slate-300">{s.name}</span>
                    <span className="text-slate-500 text-xs ml-3 font-mono">{s.cron_expression}</span>
                  </div>
                  <button onClick={() => deleteSchedule(s.id)} className="text-slate-600 hover:text-red-400">🗑️</button>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}

// ============================================
// Главное приложение
// ============================================
const TABS = [
  { id: 'dashboard', label: '📊 Дашборд', icon: '📊' },
  { id: 'login', label: '🔐 Логин', icon: '🔐' },
  { id: 'parsing', label: '🤖 Парсинг', icon: '🤖' },
  { id: 'products', label: '📦 Товары', icon: '📦' },
  { id: 'settings', label: '⚙️ Настройки', icon: '⚙️' },
  { id: 'n8n', label: '📡 n8n', icon: '📡' },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard')
  const [status, setStatus] = useState(null)

  const loadStatus = async () => {
    try {
      const data = await api('/status')
      setStatus(data)
    } catch (e) {
      console.error('Ошибка загрузки статуса:', e)
    }
  }

  useEffect(() => {
    loadStatus()
    const interval = setInterval(loadStatus, 30000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="min-h-screen bg-slate-900">
      {/* Header */}
      <header className="bg-slate-800/80 backdrop-blur border-b border-slate-700/50 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-2xl">🤖</span>
            <h1 className="text-xl font-bold text-white">1688 Agent</h1>
            <span className="text-xs bg-blue-500/20 text-blue-400 px-2 py-0.5 rounded-full">v1.0</span>
          </div>
          <div className="flex items-center gap-3">
            <StatusBadge
              ok={status?.login?.logged_in}
              label={status?.login?.logged_in ? '1688 ✓' : '1688 ✕'}
            />
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 py-6 flex gap-6">
        {/* Sidebar */}
        <nav className="w-48 flex-shrink-0">
          <div className="space-y-1 sticky top-20">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`w-full text-left px-4 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 ${
                  activeTab === tab.id
                    ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </nav>

        {/* Content */}
        <main className="flex-1 min-w-0">
          {activeTab === 'dashboard' && <DashboardTab status={status} onRefresh={loadStatus} />}
          {activeTab === 'login' && <LoginTab status={status} />}
          {activeTab === 'parsing' && <ParsingTab />}
          {activeTab === 'products' && <ProductsTab />}
          {activeTab === 'settings' && <SettingsTab />}
          {activeTab === 'n8n' && <N8nTab />}
        </main>
      </div>
    </div>
  )
}
