from __future__ import annotations

from solana_bot.tokens import CHAIN_IDS, SOL_MINT, USDC, USDT

_STABLE = {"USDC", "USDT", "PYUSD", "USDG", "USDS", "USD1", "USDE", "JUPUSD", "FDUSD", "USDP", "AUSD"}


def is_stable_symbol(symbol: str) -> bool:
    return (symbol or "").upper() in _STABLE


def fair_px(oracles, mint: str, symbol: str) -> float | None:
    if oracles is not None:
        px = oracles.usd(mint)
        if px and px > 0:
            return px
        if is_stable_symbol(symbol):
            return oracles.usd(USDC.mint) or oracles.usd(USDT.mint) or 1.0
    if is_stable_symbol(symbol):
        return 1.0
    return None


def canonical_chain(chain: str) -> str:
    raw = (chain or "").strip()
    mapping = {
        "SOL": "solana",
        "ETH": "ethereum",
        "BAS": "base",
        "ARB": "arbitrum",
        "BSC": "bsc",
        "POL": "polygon",
        "AVA": "avalanche",
        "OPT": "optimism",
        "OP": "optimism",
        "TRX": "tron",
        "SUI": "sui",
    }
    if raw in mapping:
        return mapping[raw]
    return raw.lower() or "solana"


def opportunity_key(from_chain: str, from_mint: str, to_chain: str, to_mint: str) -> str:
    return (
        f"{canonical_chain(from_chain)}:{_norm_addr(from_mint)}:"
        f"{canonical_chain(to_chain)}:{_norm_addr(to_mint)}"
    )


def _norm_addr(addr: str) -> str:
    a = (addr or "").strip()
    if a.startswith("0x"):
        return a.lower()
    return a


def from_solana(chain: str) -> bool:
    return canonical_chain(chain) == "solana"


def jumper_url(from_chain: str, to_chain: str, from_mint: str, to_mint: str) -> str:
    fc = CHAIN_IDS.get(canonical_chain(from_chain), {}).get("lifi")
    tc = CHAIN_IDS.get(canonical_chain(to_chain), {}).get("lifi")
    if not fc or not tc:
        return "https://jumper.exchange/"
    return (
        f"https://jumper.exchange/swap?fromChain={fc}&fromToken={from_mint}"
        f"&toChain={tc}&toToken={to_mint}"
    )


def debridge_url(from_chain: str, to_chain: str, from_mint: str, to_mint: str) -> str:
    fc = CHAIN_IDS.get(canonical_chain(from_chain), {}).get("debridge")
    tc = CHAIN_IDS.get(canonical_chain(to_chain), {}).get("debridge")
    if not fc or not tc:
        return "https://app.debridge.finance/"
    return (
        f"https://app.debridge.finance/deswap?inputChain={fc}&outputChain={tc}"
        f"&inputCurrency={from_mint}&outputCurrency={to_mint}"
    )


def mayan_url(from_chain: str, to_chain: str, from_mint: str, to_mint: str) -> str:
    return (
        "https://swap.mayan.finance/swap"
        f"?fromChain={canonical_chain(from_chain)}&toChain={canonical_chain(to_chain)}"
        f"&fromToken={from_mint}&toToken={to_mint}"
    )


def jupiter_url(from_mint: str, to_mint: str) -> str:
    src = from_mint or SOL_MINT
    dst = to_mint or USDC.mint
    return f"https://jup.ag/swap/{src}-{dst}"


def allbridge_url() -> str:
    return "https://core.allbridge.io/"
