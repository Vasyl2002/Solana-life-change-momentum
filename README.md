# Solana life-change momentum

Бот **только из Solana**. Смотрит свапы на чейне и бриджи **с Solana наружу** (не входы в Solana). Алерт, если дыра ≥ +20% к 1 SOL. В одном сообщении — **все площадки**, где эту ногу можно взять (Jupiter, Mayan, deBridge, Li.Fi, Allbridge).

Имеется в виду кейс вроде Allbridge Core (июль 2026): пул/стейбл проебался, и один свап тысяч на $3k напечатал сотни тысяч. Обычный 0.3% спред, мемчики с гавно-капой и тонкие пулы — молчим. Нормально, если неделями тихо.

Каждый день в **21:00** (Киев) в телегу уходит короткий пинг: бот работает, всё в порядке. Остальное время молчит, пока нет жирной дыры.

## Что сканирует

| Слой | Где | Зачем |
| --- | --- | --- |
| Все DEX на Solana | Jupiter quote (Raydium, Orca, Meteora, Phoenix, …) | Лучший executable свап на чейне |
| Пулы бриджа | Allbridge Core `token-info` + stableswap | Тот самый класс дыр USDT↔USDC |
| Кросс-чейн с Solana | Mayan, deBridge DLN, Li.Fi | Бридж SOL/USDC/USDT, если курс улетел |

Котировка всегда **на ~1 SOL**. Fair price — Jupiter Price API (oracle), не «пул сам себе $1».

## Вселенная (антиспам)

- Топ-5 по капе Solana-экосистемы **с реальной ликвидностью на Solana** (≥ $2m).
- **Все нормальные USD-стейблы** на Solana (USDC, USDT, PYUSD, USDG, USDS, USD1, USDe, JupUSD, …).
- Алерт один раз на направление. Повтор — через 6 часов, либо если дыра выросла ещё на 15 п.п.
- Кандидаты хранятся молча: цена должна появиться в двух обычных сканах и пережить отдельную свежую перепроверку всех площадок. Только после этого уходит Telegram-алерт.

Бот **не торгует**. Только смотрит и пишет.

## Закинуть на сервак через git

Репа: `https://github.com/Vasyl2002/Solana-life-change-momentum`

Пока PR не влит в `main`, клонируй ветку бота. После мержа можно клонировать `main`.

### 1. Telegram-бот

1. В Telegram открой [@BotFather](https://t.me/BotFather) → `/newbot` → забери токен.
2. Напиши своему боту любое сообщение.
3. Chat ID: открой `https://api.telegram.org/bot<TOKEN>/getUpdates` и возьми `chat.id`. Для лички это число вроде `123456789`.

### 2. На сервере: git + python

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip

sudo mkdir -p /opt/solana-momentum
sudo chown "$USER":"$USER" /opt/solana-momentum
cd /opt/solana-momentum

git clone -b cursor/solana-mispricing-bot-38f0 \
  https://github.com/Vasyl2002/Solana-life-change-momentum.git .

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env
```

В `.env` обязательно:

```
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_CHAT_ID=123456789
TIMEZONE=Europe/Kyiv
HEARTBEAT_HOUR=21
# Публичные адреса, без них бриджи намеренно выключены.
SOLANA_WALLET_ADDRESS=<ваш публичный Solana-адрес>
EVM_RECIPIENT_ADDRESS=<ваш публичный EVM-адрес>
```

Если репа приватная, либо поставь SSH-ключ на сервер и клонируй `git@github.com:Vasyl2002/Solana-life-change-momentum.git`, либо personal access token в HTTPS URL.

Проверка одним кругом (в телегу уйдёт только если как раз 21:00 или есть дыра):

```bash
cd /opt/solana-momentum
source .venv/bin/activate
python -m solana_bot --once
```

### 3. Держать постоянно (systemd)

```bash
sudo cp /opt/solana-momentum/deploy/solana-momentum.service /etc/systemd/system/
sudo nano /etc/systemd/system/solana-momentum.service
```

Поправь `User=` на своего юзера на серваке (не обязательно `ubuntu`). Потом:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now solana-momentum
sudo systemctl status solana-momentum
journalctl -u solana-momentum -f
```

Обновить код позже:

```bash
cd /opt/solana-momentum
git pull
source .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart solana-momentum
```

### Docker, если так привычнее

```bash
cd /opt/solana-momentum
cp .env.example .env
# заполни TELEGRAM_* в .env
docker compose up -d --build
docker compose logs -f
```

## Настройки

`.env` — токены и таймзона. `config.yaml` — порог, интервал, ликвидность.

| Ключ | Дефолт | Смысл |
| --- | --- | --- |
| `min_edge_pct` | 20 | Минимальная дыра vs oracle |
| `quote_sol` | 1 | Размер котировки в SOL |
| `scan_interval_sec` | 60 | Пауза между кругами |
| `alert_cooldown_sec` | 21600 | Антиспам на то же направление |
| `heartbeat_hour` | 21 | Ежедневный пинг «всё ок» (час 0–23). `-1` чтобы выключить |
| `timezone` | Europe/Kyiv | Таймзона пинга. Для Москвы: `Europe/Moscow` |
| `JUPITER_API_KEY` | пусто | Не обязателен. Lite API хватает |

## Тесты

```bash
python -m pytest -q
```
