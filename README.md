# Solana life-change momentum

Бот **только по Solana**. Смотрит свапы, бриджи и пулы, где можно обменять SOL / стейблы, и орёт в Telegram **только если дыра ≥ +20% к 1 SOL**.

Имеется в виду кейс вроде Allbridge Core (июль 2026): пул/стейбл проебался, и один свап тысяч на $3k напечатал сотни тысяч. Обычный 0.3% спред, мемчики с гавно-капой и тонкие пулы — молчим. Нормально, если неделями тихо.

## Что сканирует

| Слой | Где | Зачем |
| --- | --- | --- |
| Все DEX на Solana | Jupiter quote (Raydium, Orca, Meteora, Phoenix, …) | Лучший executable свап на чейне |
| Пулы бриджа | Allbridge Core `token-info` + stableswap | Тот самый класс дыр USDT↔USDC |
| Кросс-чейн с Solana | Mayan, deBridge DLN, Li.Fi | Бридж SOL/USDC/USDT, если курс улетел |

Котировка всегда **на ~1 SOL**. Fair price — Jupiter Price API (oracle), не «пул сам себе $1». Стейбл, который депегнул на CEX и на пуле одинаково, не алертится. Стейбл, который на пуле ещё $1, а по рынку $0.70 — алерт.

## Вселенная (антиспам)

- Топ-5 по капе Solana-экосистемы **с реальной ликвидностью на Solana** (≥ $2m). Обёрнутый LINK с капой «как у ETH LINK» и пулом на $4k не попадёт.
- **Все нормальные USD-стейблы** на Solana (USDC, USDT, PYUSD, USDG, USDS, USD1, USDe, JupUSD, …). Именно они умеют проебаться на десятки процентов.
- Пары: сетка топ-5, каждый стейбл vs SOL/USDC/USDT, сетка крупных стейблов между собой.
- Алерт один раз на направление. Повтор — через 6 часов, либо если дыра выросла ещё на 15 п.п.

Бот **не торгует**. Только смотрит и пишет.

## Запуск на сервере

```bash
sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip
cd /opt
git clone <this-repo> solana-momentum && cd solana-momentum
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# впиши TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID
python -m solana_bot --once   # одна проверка
python -m solana_bot          # бесконечный цикл
```

Docker:

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f
```

systemd: скопируй `deploy/solana-momentum.service` в `/etc/systemd/system/`, поправь пути, `systemctl enable --now solana-momentum`.

## Настройки

`.env` — токены. `config.yaml` — порог, интервал, ликвидность.

| Ключ | Дефолт | Смысл |
| --- | --- | --- |
| `min_edge_pct` | 20 | Минимальная дыра vs oracle |
| `quote_sol` | 1 | Размер котировки в SOL |
| `scan_interval_sec` | 60 | Пауза между кругами |
| `alert_cooldown_sec` | 21600 | Антиспам на то же направление |
| `heartbeat_hours` | 0 | 0 = никаких «я живой» в телегу |
| `JUPITER_API_KEY` | пусто | Не обязателен. Lite API хватает |

Опционально `JUPITER_API_KEY` с https://portal.jup.ag если упрёшься в rate limit.

## Тесты

```bash
python -m pytest -q
```
