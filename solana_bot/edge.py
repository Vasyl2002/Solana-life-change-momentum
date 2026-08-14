from __future__ import annotations


def edge(in_usd: float, out_usd: float) -> float:
    """How much extra value you get vs fair oracle USD. 0.20 == +20%."""
    if in_usd <= 0 or out_usd <= 0:
        return 0.0
    return (out_usd / in_usd) - 1.0


def is_fat_hit(
    in_usd: float,
    out_usd: float,
    min_edge: float,
    min_out_usd: float,
) -> bool:
    if in_usd <= 0 or out_usd < min_out_usd:
        return False
    return (out_usd / in_usd) >= (1.0 + min_edge - 1e-12)


def raw_amount(human: float, decimals: int) -> int:
    if human <= 0:
        return 0
    return max(1, int(round(human * (10 ** decimals))))


def human_amount(raw: int | str, decimals: int) -> float:
    return int(raw) / (10 ** decimals)


def size_for_sol(sol_usd: float, token_usd: float, quote_sol: float) -> float:
    """Human units of `token` equal to `quote_sol` SOL."""
    if token_usd <= 0 or sol_usd <= 0:
        return 0.0
    return (quote_sol * sol_usd) / token_usd
