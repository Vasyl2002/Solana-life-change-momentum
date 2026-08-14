from __future__ import annotations

from solana_bot.models import Token

SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT_MINT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"

SOL = Token("SOL", SOL_MINT, 9, "solana", is_stable=False, peg_usd=None)
USDC = Token("USDC", USDC_MINT, 6, "usd-coin", is_stable=True, peg_usd=1.0)
USDT = Token("USDT", USDT_MINT, 6, "tether", is_stable=True, peg_usd=1.0)

# Official / widely used Solana USD stables. Garbage tickers stay out.
STABLES: tuple[Token, ...] = (
    USDC,
    USDT,
    Token("PYUSD", "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo", 6, "paypal-usd", True, 1.0),
    Token("USDG", "2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH", 6, "global-dollar", True, 1.0),
    Token("USDS", "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA", 6, "usds", True, 1.0),
    Token("USD1", "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB", 6, "usd1-wlfi", True, 1.0),
    Token("USDe", "DEkqHyPN7GMRJ5cArtQFAWefqbZb33Hyf6s5iCwjEonT", 9, "ethena-usde", True, 1.0),
    Token("JupUSD", "JuprjznTrTSp2UFa3ZBUFgwdAmtZCq4MQCwysN55USD", 6, None, True, 1.0),
    Token("USX", "6FrrzDk5mQARGc1TDYoyVnSyRdds1t4PbtohCD6p3tgG", 6, None, True, 1.0),
    Token("FDUSD", "9zNQRsGLjNKwCUU5Gq5LR8beUCPzQMVMqKAi3SSZh54u", 6, "first-digital-usd", True, 1.0),
    Token("USDP", "HVbpJAQGNpkgBaYBZQBR1t7yFdvaYVp2vCQQfKKEN4tM", 6, "pax-dollar", True, 1.0),
    Token("AUSD", "AUSD1jCcCyPLybk1YnvPWsHQSrZ46dxwoMniN4N2UEB9", 6, "agora-dollar", True, 1.0),
    Token("CASH", "CASHx9KJUStyftLFWGvEVf59SGeG9sh5FfcnZMVPCASH", 6, None, True, 1.0),
    Token("DUSD", "DUSDt4AeLZHWYmcXnVGYdgAzjtzU5mXUVnTMdnSzAttM", 6, None, True, 1.0),
    Token("USDGO", "72puLt71H93Z9CzHuBRTwFpL4TG3WZUhnoCC7p8gxigu", 6, None, True, 1.0),
    Token("USDu", "9ckR7pPPvyPadACDTzLwK2ZAEeUJ3qGSnzPs8bVaHrSy", 6, None, True, 1.0),
    Token("EURC", "HzwqbKZw8HxMN6bF2yFZNrht3c2iXXzpKcFu7uBEDKtr", 6, "euro-coin", True, None),
)

# Known Solana mints for CoinGecko top-cap names (liquidity still filtered).
KNOWN_MINTS: dict[str, Token] = {
    "solana": SOL,
    "usd-coin": USDC,
    "tether": USDT,
    "usds": STABLES[4],
    "coinbase-wrapped-btc": Token(
        "cbBTC", "cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij", 8, "coinbase-wrapped-btc", False, None
    ),
    "wrapped-bitcoin": Token(
        "WBTC", "5XZw2LKTyrfvfiskJ78AMpackRjPcyCif1WhUsPDuVqQ", 8, "wrapped-bitcoin", False, None
    ),
    "usd1-wlfi": STABLES[5],
    "ethena-usde": STABLES[6],
    "global-dollar": STABLES[3],
    "paypal-usd": STABLES[2],
    "jito-staked-sol": Token(
        "JitoSOL", "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", 9, "jito-staked-sol", False, None
    ),
}

FALLBACK_TOP: tuple[Token, ...] = (
    USDT,
    USDC,
    SOL,
    STABLES[4],  # USDS
    KNOWN_MINTS["coinbase-wrapped-btc"],
)

# Liquid bridge legs only — junk wrapped assets stay out.
BRIDGE_SOLANA = (SOL, USDC, USDT)

EVM_USDC = {
    "ethereum": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "arbitrum": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
    "bsc": "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d",
}
EVM_USDT = {
    "ethereum": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "arbitrum": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
    "bsc": "0x55d398326f99059fF775485246999027B3197955",
    "base": "0xfde4C96c8593536E31F229EA8d73B18AE6a6e2c9",
}
EVM_NATIVE = "0x0000000000000000000000000000000000000000"

CHAIN_IDS = {
    "ethereum": {"debridge": 1, "lifi": 1, "mayan": "ethereum"},
    "base": {"debridge": 8453, "lifi": 8453, "mayan": "base"},
    "arbitrum": {"debridge": 42161, "lifi": 42161, "mayan": "arbitrum"},
    "bsc": {"debridge": 56, "lifi": 56, "mayan": "bsc"},
    "solana": {"debridge": 7565164, "lifi": 1151111081099710, "mayan": "solana"},
}

DUMMY_EVM = "0x000000000000000000000000000000000000dEaD"
DUMMY_SOL = SOL_MINT

CORE_STABLE_MINTS = {
    USDC.mint,
    USDT.mint,
    STABLES[2].mint,  # PYUSD
    STABLES[3].mint,  # USDG
    STABLES[4].mint,  # USDS
    STABLES[5].mint,  # USD1
    STABLES[6].mint,  # USDe
    STABLES[7].mint,  # JupUSD
}


def by_mint(tokens: list[Token]) -> dict[str, Token]:
    return {t.mint: t for t in tokens}
