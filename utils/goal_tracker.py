"""운동 목표 달성률 계산 모듈
최근 기록을 기준으로 시간/칼로리 합계와 비율 계산하는 코드"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict

import pandas as pd


def _safe_ratio(total: float, goal: float) -> float:
    """goal이 0 이하면 0 리턴, 그 외에는 total/goal (최대 1) 리턴함"""
    # 목표가 0 이하면 나누기 안 하고 0으로 처리함
    if goal <= 0:
        return 0.0
    return min(total / goal, 1.0)


def _filter_period(df: pd.DataFrame, period_days: int) -> pd.DataFrame:
    """date 기준으로 최근 period_days일 안에 있는 행만 남김"""
    # 데이터 없으면 그대로 돌려줌
    if df.empty:
        return df

    # 기간이 0 이하이면 필터 안 하고 전체 사용함
    if period_days <= 0:
        return df

    parsed_dates = pd.to_datetime(df["date"], errors="coerce")
    cutoff = datetime.now() - timedelta(days=period_days)
    # cutoff 이후 날짜만 남김
    mask = parsed_dates >= cutoff
    return df.loc[mask].copy()


def calculate_progress(
    df: pd.DataFrame, goal_minutes: float, goal_calories: float, period_days: int = 7
) -> Dict[str, Dict[str, float]]:
    """최근 period_days일 동안 합계/목표/비율 계산해서 dict로 정리해 줌"""
    filtered_df = _filter_period(df, period_days)
    total_minutes = float(filtered_df["duration_minutes"].sum()) if not filtered_df.empty else 0.0
    total_calories = float(filtered_df["calories"].sum()) if not filtered_df.empty else 0.0

    period_end = datetime.now()
    period_start = period_end - timedelta(days=max(period_days, 0))

    return {
        "period": {
            "days": max(period_days, 0),
            "start": period_start,
            "end": period_end,
            "has_records": not filtered_df.empty,
        },
        "duration": {
            "total": total_minutes,
            "goal": goal_minutes,
            "ratio": _safe_ratio(total_minutes, goal_minutes),
        },
        "calories": {
            "total": total_calories,
            "goal": goal_calories,
            "ratio": _safe_ratio(total_calories, goal_calories),
        },
    }
