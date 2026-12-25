import dataclasses
from typing import Any, Optional

import pandas as pd


AUTO_STRATEGY_SPEC = {
    "key": "dual_ma",
    "label": "双均线交叉",
    "runner": "run_module_strategy_backtest",
    "module_interface": True,
    "icon": "📉",
    "template": "strategy_config.html",
    "parameters": [
        {
            "name": "short_period",
            "label": "短期均线周期",
            "caster": "int",
            "default": 5,
            "description": "短周期移动平均线窗口，默认 5 日",
        },
        {
            "name": "long_period",
            "label": "长期均线周期",
            "caster": "int",
            "default": 20,
            "description": "长周期移动平均线窗口，默认 20 日",
        },
    ],
    "description": "短期均线上穿长期均线买入，下穿时卖出",
    "supported_trade_prices": ["open"],
}


@dataclasses.dataclass
class DualMaDecision:
    """双均线交叉策略。

    This strategy is tick-safe (works with partial data slices).
    """

    __tick_safe__ = True

    short_period: int = 5
    long_period: int = 20
    df: Optional[pd.DataFrame] = None

    def decide(
        self,
        open_price: float,
        close_price: float | None = None,
        avg_cost: float = 0.0,
        shares: float = 0.0,
        date: Any = None,
    ) -> str | None:
        _ = open_price, close_price, avg_cost
        if self.df is None or date is None:
            return None

        rows = self.df[self.df["date"] <= date].tail(2)
        if len(rows) < 2:
            return None

        prev_row = rows.iloc[-2]
        current_row = rows.iloc[-1]
        if any(
            pd.isna(value)
            for value in (
                prev_row["ma_short"],
                prev_row["ma_long"],
                current_row["ma_short"],
                current_row["ma_long"],
            )
        ):
            return None

        prev_short = float(prev_row["ma_short"])
        prev_long = float(prev_row["ma_long"])
        current_short = float(current_row["ma_short"])
        current_long = float(current_row["ma_long"])

        if shares <= 0 and prev_short <= prev_long and current_short > current_long:
            return "buy"
        if shares > 0 and prev_short >= prev_long and current_short < current_long:
            return "sell"
        return None


def validate_strategy_parameters(short_period: int = 5, long_period: int = 20, **kwargs) -> None:
    """校验双均线策略参数。"""
    if short_period <= 0 or long_period <= 0:
        raise ValueError('均线周期必须大于 0')
    if short_period >= long_period:
        raise ValueError('短期均线周期必须小于长期均线周期')


def prepare_backtest_data(df: pd.DataFrame, short_period: int = 5, long_period: int = 20, **kwargs) -> pd.DataFrame:
    """为双均线策略补充均线指标列。

    Uses min_periods=1 so early rows get valid indicators from partial data,
    making this safe for tick-by-tick progression mode.
    """
    prepared = df.copy()
    prepared["ma_short"] = prepared["close"].rolling(window=short_period, min_periods=1).mean()
    prepared["ma_long"] = prepared["close"].rolling(window=long_period, min_periods=1).mean()
    return prepared


def prepare_backtest_data_for_tick(df_sliding: pd.DataFrame, short_period: int = 5,
                                   long_period: int = 20, **kwargs) -> pd.DataFrame:
    """为双均线策略补充均线指标列（基于滑动窗口计算，确保不偷看未来数据）。

    与 prepare_backtest_data 的区别：
    - 接收的 df_sliding 应当只包含当前 tick 及之前的历史数据。
    - rolling 窗口计算仅基于已有数据，不会引用未来 tick 的信息。

    Args:
        df_sliding: 只包含 0~current_idx 历史数据的 DataFrame。
        short_period: 短期均线窗口周期。
        long_period: 长期均线窗口周期。
        **kwargs: 其他参数（未使用）。

    Returns:
        补充了 ma_short/ma_long 列的 DataFrame。
    """
    prepared = df_sliding.copy()
    prepared["ma_short"] = prepared["close"].rolling(window=short_period, min_periods=1).mean()  # 与 prepare_backtest_data 一致
    prepared["ma_long"] = prepared["close"].rolling(window=long_period, min_periods=1).mean()
    return prepared


def create_strategy(df: pd.DataFrame, short_period: int = 5, long_period: int = 20, **kwargs) -> DualMaDecision:
    """构造双均线策略决策器。"""
    return DualMaDecision(short_period=short_period, long_period=long_period, df=df)
