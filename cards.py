"""牌面解析、牌型比较和胜率估算。只用标准库。"""
import random

RANKS = "23456789TJQKA"
SUITS = "shdc"                      # 黑桃 红桃 方块 梅花
DECK = [r + s for r in RANKS for s in SUITS]
_T = {c: (RANKS.index(c[0]), SUITS.index(c[1])) for c in DECK}
_RN = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
_SYM = dict(zip(SUITS, "♠♥♦♣"))


def clean(cards, limit):
    """校验前端/agent 传来的牌；返回规范化后的列表，不合法抛 ValueError。"""
    if not isinstance(cards, list) or len(cards) > limit:
        raise ValueError("牌的数量不对")
    out = []
    for c in cards:
        c = str(c).strip()
        c = c[:-1].upper().replace("10", "T") + c[-1:].lower() if len(c) in (2, 3) else c
        if c not in _T or c in out:
            raise ValueError("有不认识或重复的牌")
        out.append(c)
    return out


def pretty(cards):
    return " ".join(_RN[_T[c][0]] + _SYM[c[1]] for c in cards)


def _straight(mask):
    m = (mask << 1) | (mask >> 12)            # A 同时当最小
    for hi in range(12, 2, -1):
        if (m >> (hi - 3)) & 31 == 31:
            return hi
    return None


def best(tuples):
    """5~7 张牌 (rank, suit) 里最大的牌型，返回可直接比较大小的元组。"""
    rc, sc = [0] * 13, [0] * 4
    for r, s in tuples:
        rc[r] += 1
        sc[s] += 1
    flush = None
    for s in range(4):
        if sc[s] >= 5:
            fr = sorted((r for r, x in tuples if x == s), reverse=True)
            fm = 0
            for r in fr:
                fm |= 1 << r
            hi = _straight(fm)
            if hi is not None:
                return (8, hi)
            flush = (5, *fr[:5])
    groups = sorted(((n, r) for r, n in enumerate(rc) if n), reverse=True)
    (n1, r1), (n2, r2) = groups[0], groups[1]
    if n1 == 4:
        return (7, r1, max(r for n, r in groups[1:]))
    if n1 == 3 and n2 >= 2:
        return (6, r1, r2)
    if flush:
        return flush
    mask = 0
    for n, r in groups:
        mask |= 1 << r
    hi = _straight(mask)
    if hi is not None:
        return (4, hi)
    rest = sorted((r for n, r in groups), reverse=True)
    if n1 == 3:
        return (3, r1, *[r for r in rest if r != r1][:2])
    if n1 == 2 and n2 == 2:
        return (2, r1, r2, max(r for r in rest if r not in (r1, r2)))
    if n1 == 2:
        return (1, r1, *[r for r in rest if r != r1][:3])
    return (0, *rest[:5])


def score(cards):
    return best([_T[c] for c in cards])


def name(sc):
    """牌型的中文名，比如「两对 A 和 8」。"""
    k, r = sc[0], [_RN[x] for x in sc[1:]]
    if k == 8:
        return "皇家同花顺" if sc[1] == 12 else f"同花顺 {r[0]} 高"
    return [f"高牌 {r[0]}", f"一对 {r[0]}", f"两对 {r[0]} 和 {r[1] if len(r) > 1 else ''}", f"三条 {r[0]}",
            f"顺子 {r[0]} 高", f"同花 {r[0]} 高", f"葫芦 {r[0]} 带 {r[1] if len(r) > 1 else ''}", f"四条 {r[0]}"][k]


def equity(hole, board, opponents, iters=1000, rng=random):
    """蒙特卡洛估算胜率（平分按份额算）。对手按随机手牌处理。"""
    used = set(hole) | set(board)
    deck = [_T[c] for c in DECK if c not in used]
    mine, fixed = [_T[c] for c in hole], [_T[c] for c in board]
    need = 5 - len(fixed)
    take = need + 2 * opponents
    total = 0.0
    for _ in range(iters):
        draw = rng.sample(deck, take)
        b = fixed + draw[:need]
        me = best(mine + b)
        share = 1
        for k in range(opponents):
            o = best(draw[need + 2 * k:need + 2 * k + 2] + b)
            if o > me:
                share = 0
                break
            if o == me:
                share += 1
        if share:
            total += 1 / share
    return total / iters
