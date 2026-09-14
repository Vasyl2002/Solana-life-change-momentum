from __future__ import annotations


def get_d(x: float, y: float, amp: float) -> float:
    """Curve-style invariant D for a 2-asset stableswap."""
    n = 2.0
    s = x + y
    if s <= 0 or x <= 0 or y <= 0:
        return 0.0
    d = s
    ann = amp * n
    for _ in range(64):
        dp = d * d * d / (n * n * x * y)
        d_new = (ann * s + dp * n) * d / ((ann - 1.0) * d + (n + 1.0) * dp)
        if abs(d_new - d) < 1e-6:
            return d_new
        d = d_new
    return d


def get_y(x_new: float, d: float, amp: float) -> float:
    """Solve for the other reserve given new x and invariant D."""
    n = 2.0
    if x_new <= 0 or d <= 0:
        return 0.0
    ann = amp * n
    c = d * d * d / (n * n * x_new * ann)
    b = x_new + d / ann
    y = d
    for _ in range(64):
        y_new = (y * y + c) / (2.0 * y + b - d)
        if abs(y_new - y) < 1e-6:
            return y_new
        y = y_new
    return y


def swap_out(balance_in: float, balance_out: float, dx: float, amp: float, fee: float = 0.0) -> float:
    """Output tokens for swapping dx of the input asset through a 2-pool stableswap."""
    if dx <= 0 or balance_in <= 0 or balance_out <= 0 or amp <= 0:
        return 0.0
    d = get_d(balance_in, balance_out, amp)
    y = get_y(balance_in + dx, d, amp)
    dy = balance_out - y
    if dy <= 0:
        return 0.0
    return dy * (1.0 - fee)
