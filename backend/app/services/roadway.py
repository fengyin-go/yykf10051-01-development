"""桩号与路段区间运算。

统一负责 K12+300 风格桩号的解析/格式化，以及封闭区间的合并、扣减和长度
统计。区间一律用 ``(起点米, 终点米)`` 两个浮点数表示，起止相接的区间合并后
只计一次长度，边界点不会形成额外工段。
"""
from __future__ import annotations

import re

STAKE_PATTERN = re.compile(r"^\s*K?\s*(\d+)\s*\+\s*(\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
# 一段“起桩～终桩”文本里的两个桩号。
RANGE_PATTERN = re.compile(
    r"K?\s*\d+\s*\+\s*\d+(?:\.\d+)?", re.IGNORECASE
)
EPSILON = 1e-9


def parse_stake(text: object) -> float:
    """把 ``K12+300`` 解析成从路线起点算起的米数 12300.0。"""
    if text is None:
        raise ValueError("桩号不能为空")
    match = STAKE_PATTERN.match(str(text))
    if not match:
        raise ValueError(f"桩号「{text}」格式不正确，应为 K12+300 形式")
    kilometer, meter = match.groups()
    return int(kilometer) * 1000 + float(meter)


def format_stake(value: float) -> str:
    """米数还原成桩号文本，整米补齐三位，零头保留三位小数。"""
    kilometer = int(value // 1000)
    meter = value - kilometer * 1000
    if abs(meter - round(meter)) < EPSILON:
        meter_text = f"{int(round(meter)):03d}"
    else:
        meter_text = f"{meter:.3f}".rstrip("0").rstrip(".")
    return f"K{kilometer}+{meter_text}"


def parse_range(start_text: object, end_text: object) -> tuple[float, float]:
    """解析一对桩号并保证起点严格小于终点。"""
    start = parse_stake(start_text)
    end = parse_stake(end_text)
    if end <= start:
        raise ValueError(
            f"终点桩号{format_stake(end)}必须大于起点桩号{format_stake(start)}"
        )
    return start, end


def parse_range_text(text: object) -> tuple[float, float]:
    """从 ``K12+000～K12+100`` 这样的自由文本里提取一个区间。"""
    pieces = RANGE_PATTERN.findall(str(text or ""))
    if len(pieces) != 2:
        raise ValueError(f"桩号范围「{text}」应包含起止两个桩号，如 K12+000～K12+100")
    return parse_range(pieces[0], pieces[1])


def merge(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """合并相交或首尾相接的区间，交接点不产生额外工段。"""
    ordered = sorted(intervals, key=lambda item: item[0])
    merged: list[tuple[float, float]] = []
    for start, end in ordered:
        if end <= start:
            continue
        if not merged or start > merged[-1][1] + EPSILON:
            merged.append((start, end))
        elif end > merged[-1][1]:
            merged[-1] = (merged[-1][0], end)
    return merged


def subtract(
    intervals: list[tuple[float, float]],
    cuts: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """返回 ``intervals`` 扣除 ``cuts`` 覆盖部分后的剩余正长度区间。"""
    cut_union = merge(cuts)
    remaining: list[tuple[float, float]] = []
    for start, end in merge(intervals):
        cursor = start
        for cut_start, cut_end in cut_union:
            if cut_end <= cursor:
                continue
            if cut_start >= end:
                break
            if cut_start > cursor:
                remaining.append((cursor, min(cut_start, end)))
            cursor = max(cursor, cut_end)
            if cursor >= end:
                break
        if cursor < end - EPSILON:
            remaining.append((cursor, end))
    return [(start, end) for start, end in remaining if end - start > EPSILON]


def overlaps(first: tuple[float, float], second: tuple[float, float]) -> bool:
    """两个区间是否存在正长度重叠（首尾相接不算冲突）。"""
    return min(first[1], second[1]) - max(first[0], second[0]) > EPSILON


def total_length(intervals: list[tuple[float, float]]) -> float:
    """合并后的净长度，相接边界只计一次。"""
    return round(sum(end - start for start, end in merge(intervals)), 3)


def format_interval(interval: tuple[float, float]) -> str:
    return f"{format_stake(interval[0])}～{format_stake(interval[1])}"


def format_intervals(intervals: list[tuple[float, float]]) -> str:
    merged = merge(intervals)
    return "、".join(format_interval(item) for item in merged) if merged else "无"
