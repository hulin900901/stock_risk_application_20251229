"""
策略和交易相关数据模型
"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, Text, Date, BigInteger, DECIMAL, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime

from . import Base, TimestampMixin


class Strategy(Base, TimestampMixin):
    """策略模型"""
    __tablename__ = 'strategies'
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='策略ID')
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, comment='用户ID')
    name = Column(String(100), nullable=False, comment='策略名称')
    type = Column(String(50), nullable=False, index=True, comment='策略类型')
    description = Column(Text, comment='策略描述')
    parameters = Column(JSON, comment='策略参数(JSON格式)')
    status = Column(String(20), default='inactive', index=True, comment='状态：active, inactive, testing')
    is_live = Column(Boolean, default=False, comment='是否实盘运行')
    initial_cash = Column(DECIMAL(20, 2), comment='初始资金')
    current_value = Column(DECIMAL(20, 2), comment='当前净值')
    total_return = Column(DECIMAL(10, 4), comment='累计收益率(%)')
    annual_return = Column(DECIMAL(10, 4), comment='年化收益率(%)')
    sharpe_ratio = Column(DECIMAL(10, 4), comment='夏普比率')
    max_drawdown = Column(DECIMAL(10, 4), comment='最大回撤(%)')
    win_rate = Column(DECIMAL(10, 4), comment='胜率(%)')
    
    # 关系
    backtest_records = relationship('BacktestRecord', back_populates='strategy')
    orders = relationship('TradeOrder', back_populates='strategy')
    positions = relationship('Position', back_populates='strategy')
    
    def __repr__(self):
        return f"<Strategy(id={self.id}, name='{self.name}', type='{self.type}')>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'type': self.type,
            'description': self.description,
            'parameters': self.parameters,
            'status': self.status,
            'is_live': self.is_live,
            'initial_cash': float(self.initial_cash) if self.initial_cash else None,
            'current_value': float(self.current_value) if self.current_value else None,
            'total_return': float(self.total_return) if self.total_return else None,
            'sharpe_ratio': float(self.sharpe_ratio) if self.sharpe_ratio else None,
            'max_drawdown': float(self.max_drawdown) if self.max_drawdown else None,
        }


class BacktestRecord(Base, TimestampMixin):
    """回测记录模型"""
    __tablename__ = 'backtest_records'
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='回测ID')
    strategy_id = Column(Integer, ForeignKey('strategies.id', ondelete='CASCADE'), nullable=False, comment='策略ID')
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, comment='用户ID')
    start_date = Column(Date, nullable=False, comment='回测开始日期')
    end_date = Column(Date, nullable=False, comment='回测结束日期')
    initial_cash = Column(DECIMAL(20, 2), nullable=False, comment='初始资金')
    final_value = Column(DECIMAL(20, 2), comment='最终净值')
    total_return = Column(DECIMAL(10, 4), comment='总收益率(%)')
    annual_return = Column(DECIMAL(10, 4), comment='年化收益率(%)')
    sharpe_ratio = Column(DECIMAL(10, 4), comment='夏普比率')
    max_drawdown = Column(DECIMAL(10, 4), comment='最大回撤(%)')
    win_rate = Column(DECIMAL(10, 4), comment='胜率(%)')
    total_trades = Column(Integer, comment='总交易次数')
    commission_paid = Column(DECIMAL(20, 2), comment='佣金支出')
    parameters = Column(JSON, comment='回测参数')
    results = Column(JSON, comment='详细结果(JSON格式)')
    status = Column(String(20), default='pending', index=True, comment='状态：pending, running, completed, failed')
    error_message = Column(Text, comment='错误信息')
    completed_at = Column(DateTime, comment='完成时间')
    
    # 关系
    strategy = relationship('Strategy', back_populates='backtest_records')
    
    def __repr__(self):
        return f"<BacktestRecord(id={self.id}, strategy_id={self.strategy_id}, status='{self.status}')>"


class TradeOrder(Base, TimestampMixin):
    """交易订单模型"""
    __tablename__ = 'trade_orders'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='订单ID')
    strategy_id = Column(Integer, ForeignKey('strategies.id', ondelete='CASCADE'), nullable=False, comment='策略ID')
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, comment='用户ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    stock_name = Column(String(50), comment='股票名称')
    order_type = Column(String(10), nullable=False, comment='订单类型：buy, sell')
    order_status = Column(String(20), default='pending', index=True, comment='订单状态：pending, submitted, filled, cancelled, rejected')
    quantity = Column(Integer, nullable=False, comment='数量(股)')
    price = Column(DECIMAL(10, 2), comment='委托价格')
    filled_quantity = Column(Integer, default=0, comment='成交数量')
    filled_price = Column(DECIMAL(10, 2), comment='成交价格')
    commission = Column(DECIMAL(10, 2), default=0, comment='佣金')
    order_time = Column(DateTime, default=datetime.now, comment='下单时间')
    filled_time = Column(DateTime, comment='成交时间')
    cancelled_time = Column(DateTime, comment='撤单时间')
    notes = Column(Text, comment='备注')
    
    # 关系
    strategy = relationship('Strategy', back_populates='orders')
    
    def __repr__(self):
        return f"<TradeOrder(id={self.id}, ts_code='{self.ts_code}', type='{self.order_type}', status='{self.order_status}')>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'strategy_id': self.strategy_id,
            'ts_code': self.ts_code,
            'stock_name': self.stock_name,
            'order_type': self.order_type,
            'order_status': self.order_status,
            'quantity': self.quantity,
            'price': float(self.price) if self.price else None,
            'filled_quantity': self.filled_quantity,
            'filled_price': float(self.filled_price) if self.filled_price else None,
            'order_time': self.order_time.isoformat() if self.order_time else None,
        }


class Position(Base, TimestampMixin):
    """持仓模型"""
    __tablename__ = 'positions'
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='持仓ID')
    strategy_id = Column(Integer, ForeignKey('strategies.id', ondelete='CASCADE'), nullable=False, comment='策略ID')
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, comment='用户ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    stock_name = Column(String(50), comment='股票名称')
    quantity = Column(Integer, nullable=False, comment='持仓数量')
    available_quantity = Column(Integer, nullable=False, comment='可用数量')
    cost_price = Column(DECIMAL(10, 2), nullable=False, comment='成本价')
    current_price = Column(DECIMAL(10, 2), comment='当前价')
    market_value = Column(DECIMAL(20, 2), comment='市值')
    profit_loss = Column(DECIMAL(20, 2), comment='盈亏')
    profit_loss_pct = Column(DECIMAL(10, 4), comment='盈亏比例(%)')
    first_buy_date = Column(Date, comment='首次买入日期')
    last_trade_date = Column(Date, comment='最后交易日期')
    is_active = Column(Boolean, default=True, index=True, comment='是否有效')
    
    # 关系
    strategy = relationship('Strategy', back_populates='positions')
    
    def __repr__(self):
        return f"<Position(id={self.id}, ts_code='{self.ts_code}', quantity={self.quantity})>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'strategy_id': self.strategy_id,
            'ts_code': self.ts_code,
            'stock_name': self.stock_name,
            'quantity': self.quantity,
            'cost_price': float(self.cost_price) if self.cost_price else None,
            'current_price': float(self.current_price) if self.current_price else None,
            'market_value': float(self.market_value) if self.market_value else None,
            'profit_loss': float(self.profit_loss) if self.profit_loss else None,
            'profit_loss_pct': float(self.profit_loss_pct) if self.profit_loss_pct else None,
        }


class StrategyPerformance(Base):
    """策略绩效历史模型"""
    __tablename__ = 'strategy_performance'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    strategy_id = Column(Integer, ForeignKey('strategies.id', ondelete='CASCADE'), nullable=False, comment='策略ID')
    trade_date = Column(Date, nullable=False, index=True, comment='交易日期')
    net_value = Column(DECIMAL(20, 2), comment='净值')
    daily_return = Column(DECIMAL(10, 4), comment='日收益率(%)')
    cumulative_return = Column(DECIMAL(10, 4), comment='累计收益率(%)')
    drawdown = Column(DECIMAL(10, 4), comment='回撤(%)')
    positions_count = Column(Integer, comment='持仓股票数')
    total_market_value = Column(DECIMAL(20, 2), comment='总市值')
    cash_balance = Column(DECIMAL(20, 2), comment='现金余额')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    
    def __repr__(self):
        return f"<StrategyPerformance(strategy_id={self.strategy_id}, date='{self.trade_date}')>"


class AlertRecord(Base):
    """预警记录模型"""
    __tablename__ = 'alert_records'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='预警ID')
    alert_type = Column(String(50), nullable=False, index=True, comment='预警类型')
    severity = Column(String(20), nullable=False, index=True, comment='严重程度：info, warning, error, critical')
    title = Column(String(200), nullable=False, comment='预警标题')
    message = Column(Text, comment='预警内容')
    strategy_id = Column(Integer, ForeignKey('strategies.id', ondelete='SET NULL'), comment='关联策略ID')
    user_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'), comment='用户ID')
    is_read = Column(Boolean, default=False, index=True, comment='是否已读')
    is_handled = Column(Boolean, default=False, comment='是否已处理')
    handled_at = Column(DateTime, comment='处理时间')
    handled_by = Column(Integer, comment='处理人ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    
    def __repr__(self):
        return f"<AlertRecord(id={self.id}, type='{self.alert_type}', severity='{self.severity}')>"


__all__ = [
    'Strategy', 'BacktestRecord', 'TradeOrder', 'Position', 
    'StrategyPerformance', 'AlertRecord'
]
