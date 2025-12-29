"""
回测引擎
执行策略回测并生成性能报告
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass, field

from src.strategies.base_strategy import BaseStrategy, Signal
from src.utils.logger import logger
from src.utils.decorators import timing


@dataclass
class BacktestConfig:
    """回测配置"""
    initial_cash: float = 100000.0  # 初始资金
    commission: float = 0.0003  # 佣金率
    stamp_tax: float = 0.001  # 印花税率（仅卖出）
    slippage: float = 0.0  # 滑点
    min_trade_unit: int = 100  # 最小交易单位（股）
    
    # 风险控制
    max_position_pct: float = 0.3  # 单个股票最大仓位比例
    max_total_position_pct: float = 0.95  # 最大总仓位比例
    stop_loss_pct: float = 0.1  # 止损比例
    take_profit_pct: float = 0.2  # 止盈比例


@dataclass
class Trade:
    """交易记录"""
    ts_code: str
    signal: str  # 'buy' or 'sell'
    price: float
    quantity: int
    timestamp: datetime
    commission: float = 0.0
    tax: float = 0.0
    
    @property
    def value(self) -> float:
        """交易金额"""
        return self.price * self.quantity
    
    @property
    def total_cost(self) -> float:
        """总成本（包含佣金和税费）"""
        return self.commission + self.tax


@dataclass
class Position:
    """持仓信息"""
    ts_code: str
    quantity: int = 0
    cost_price: float = 0.0
    current_price: float = 0.0
    
    @property
    def market_value(self) -> float:
        """市值"""
        return self.current_price * self.quantity
    
    @property
    def profit_loss(self) -> float:
        """浮动盈亏"""
        return (self.current_price - self.cost_price) * self.quantity
    
    @property
    def profit_loss_pct(self) -> float:
        """盈亏比例"""
        if self.cost_price == 0:
            return 0
        return (self.current_price - self.cost_price) / self.cost_price


class BacktestEngine:
    """回测引擎"""
    
    def __init__(self, strategy: BaseStrategy, config: BacktestConfig = None):
        """
        初始化回测引擎
        
        Args:
            strategy: 交易策略
            config: 回测配置
        """
        self.strategy = strategy
        self.config = config or BacktestConfig()
        
        # 账户状态
        self.cash = self.config.initial_cash
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.portfolio_values: List[float] = []
        self.dates: List[datetime] = []
        
        # 性能指标
        self.metrics = {}
        
        logger.info(f"初始化回测引擎，策略: {strategy.name}, 初始资金: {self.cash}")
    
    @timing
    def run(self, data: Dict[str, pd.DataFrame], start_date: str = None, 
            end_date: str = None) -> Dict[str, Any]:
        """
        运行回测
        
        Args:
            data: {股票代码: DataFrame} 包含OHLCV数据
            start_date: 回测开始日期
            end_date: 回测结束日期
        
        Returns:
            dict: 回测结果
        """
        logger.info(f"开始回测，股票数量: {len(data)}")
        
        # 初始化策略
        self.strategy.initialize(self.config.initial_cash)
        self.cash = self.config.initial_cash
        self.positions = {}
        self.trades = []
        self.portfolio_values = [self.config.initial_cash]
        
        # 获取所有交易日期
        all_dates = self._get_all_dates(data, start_date, end_date)
        self.dates = all_dates
        
        # 逐日回测
        for date in all_dates:
            self._process_date(date, data)
        
        # 计算性能指标
        self.metrics = self._calculate_metrics()
        
        logger.info(f"回测完成，总交易次数: {len(self.trades)}, 最终净值: {self.portfolio_values[-1]:.2f}")
        
        return {
            'config': self.config,
            'trades': self.trades,
            'portfolio_values': self.portfolio_values,
            'dates': self.dates,
            'metrics': self.metrics,
            'final_positions': self.positions
        }
    
    def _get_all_dates(self, data: Dict[str, pd.DataFrame], 
                      start_date: str = None, end_date: str = None) -> List[datetime]:
        """获取所有交易日期"""
        all_dates = set()
        for df in data.values():
            dates = pd.to_datetime(df['trade_date'], format='%Y%m%d')
            if start_date:
                dates = dates[dates >= pd.to_datetime(start_date)]
            if end_date:
                dates = dates[dates <= pd.to_datetime(end_date)]
            all_dates.update(dates)
        
        return sorted(all_dates)
    
    def _process_date(self, date: datetime, data: Dict[str, pd.DataFrame]):
        """处理单个交易日"""
        # 更新持仓价格
        for ts_code, position in self.positions.items():
            if ts_code in data:
                df = data[ts_code]
                df_date = pd.to_datetime(df['trade_date'], format='%Y%m%d')
                row = df[df_date == date]
                if not row.empty:
                    position.current_price = row['close'].iloc[0]
        
        # 计算当前组合价值
        portfolio_value = self._get_portfolio_value()
        self.portfolio_values.append(portfolio_value)
        
        # 对每个股票生成信号
        for ts_code, df in data.items():
            df_date = pd.to_datetime(df['trade_date'], format='%Y%m%d')
            current_idx = df[df_date == date].index
            
            if len(current_idx) == 0:
                continue
            
            current_idx = current_idx[0]
            
            # 准备上下文
            history = df.loc[:current_idx]
            context = {
                'history': history,
                'position': self.positions.get(ts_code, Position(ts_code)).quantity,
                'cash': self.cash,
                'portfolio_value': portfolio_value
            }
            
            # 生成信号
            signal = self.strategy.on_bar(df.loc[current_idx], context)
            
            # 执行交易
            if signal == Signal.BUY:
                self._execute_buy(ts_code, df.loc[current_idx], date)
            elif signal == Signal.SELL:
                self._execute_sell(ts_code, df.loc[current_idx], date)
    
    def _execute_buy(self, ts_code: str, bar: pd.Series, timestamp: datetime):
        """执行买入"""
        price = bar['close']
        
        # 计算可买数量
        available_cash = self.cash * self.config.max_position_pct
        max_quantity = int(available_cash / price / self.config.min_trade_unit) * self.config.min_trade_unit
        
        if max_quantity < self.config.min_trade_unit:
            logger.debug(f"资金不足，无法买入 {ts_code}")
            return
        
        quantity = max_quantity
        value = price * quantity
        commission = value * self.config.commission
        total_cost = value + commission
        
        if total_cost > self.cash:
            quantity = int((self.cash / (price * (1 + self.config.commission))) / self.config.min_trade_unit) * self.config.min_trade_unit
            if quantity < self.config.min_trade_unit:
                return
            value = price * quantity
            commission = value * self.config.commission
            total_cost = value + commission
        
        # 更新持仓
        if ts_code not in self.positions:
            self.positions[ts_code] = Position(ts_code)
        
        position = self.positions[ts_code]
        total_quantity = position.quantity + quantity
        total_value = position.cost_price * position.quantity + value
        position.cost_price = total_value / total_quantity if total_quantity > 0 else price
        position.quantity = total_quantity
        position.current_price = price
        
        # 更新现金
        self.cash -= total_cost
        
        # 记录交易
        trade = Trade(
            ts_code=ts_code,
            signal='buy',
            price=price,
            quantity=quantity,
            timestamp=timestamp,
            commission=commission
        )
        self.trades.append(trade)
        
        logger.debug(f"买入 {ts_code} {quantity}股 @ {price:.2f}, 手续费: {commission:.2f}")
    
    def _execute_sell(self, ts_code: str, bar: pd.Series, timestamp: datetime):
        """执行卖出"""
        if ts_code not in self.positions or self.positions[ts_code].quantity == 0:
            return
        
        position = self.positions[ts_code]
        price = bar['close']
        quantity = position.quantity
        value = price * quantity
        
        commission = value * self.config.commission
        tax = value * self.config.stamp_tax
        total_cost = commission + tax
        
        # 更新现金
        self.cash += value - total_cost
        
        # 更新持仓
        position.quantity = 0
        position.cost_price = 0
        
        # 记录交易
        trade = Trade(
            ts_code=ts_code,
            signal='sell',
            price=price,
            quantity=quantity,
            timestamp=timestamp,
            commission=commission,
            tax=tax
        )
        self.trades.append(trade)
        
        logger.debug(f"卖出 {ts_code} {quantity}股 @ {price:.2f}, 手续费: {commission:.2f}, 印花税: {tax:.2f}")
    
    def _get_portfolio_value(self) -> float:
        """计算当前组合价值"""
        market_value = sum(pos.market_value for pos in self.positions.values())
        return self.cash + market_value
    
    def _calculate_metrics(self) -> Dict[str, float]:
        """计算性能指标"""
        if len(self.portfolio_values) < 2:
            return {}
        
        values = pd.Series(self.portfolio_values)
        returns = values.pct_change().dropna()
        
        # 总收益率
        total_return = (values.iloc[-1] - self.config.initial_cash) / self.config.initial_cash
        
        # 年化收益率
        n_days = len(values)
        annual_return = (1 + total_return) ** (252 / n_days) - 1 if n_days > 0 else 0
        
        # 夏普比率
        risk_free_rate = 0.03 / 252
        excess_returns = returns - risk_free_rate
        sharpe_ratio = (excess_returns.mean() / excess_returns.std() * np.sqrt(252)) if excess_returns.std() != 0 else 0
        
        # 最大回撤
        cummax = values.cummax()
        drawdown = (values - cummax) / cummax
        max_drawdown = drawdown.min()
        
        # 胜率
        buy_trades = [t for t in self.trades if t.signal == 'buy']
        sell_trades = [t for t in self.trades if t.signal == 'sell']
        
        winning_trades = 0
        for sell in sell_trades:
            # 找到对应的买入
            buys = [b for b in buy_trades if b.ts_code == sell.ts_code and b.timestamp < sell.timestamp]
            if buys:
                buy = buys[-1]  # 最近的买入
                if sell.price > buy.price:
                    winning_trades += 1
        
        win_rate = winning_trades / len(sell_trades) if sell_trades else 0
        
        # 波动率
        volatility = returns.std() * np.sqrt(252)
        
        return {
            'total_return': total_return,
            'annual_return': annual_return,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'volatility': volatility,
            'total_trades': len(self.trades),
            'final_value': values.iloc[-1]
        }
    
    def get_trades_df(self) -> pd.DataFrame:
        """获取交易记录DataFrame"""
        if not self.trades:
            return pd.DataFrame()
        
        records = []
        for trade in self.trades:
            records.append({
                'ts_code': trade.ts_code,
                'signal': trade.signal,
                'price': trade.price,
                'quantity': trade.quantity,
                'value': trade.value,
                'commission': trade.commission,
                'tax': trade.tax,
                'timestamp': trade.timestamp
            })
        
        return pd.DataFrame(records)
    
    def get_portfolio_df(self) -> pd.DataFrame:
        """获取组合净值曲线DataFrame"""
        return pd.DataFrame({
            'date': self.dates,
            'portfolio_value': self.portfolio_values[1:]  # 去掉初始值
        })


__all__ = ['BacktestEngine', 'BacktestConfig', 'Trade', 'Position']
