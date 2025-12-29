"""
股票相关数据模型
"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, Text, Date, BigInteger, DECIMAL
from sqlalchemy.orm import relationship
from datetime import datetime

from . import Base, TimestampMixin


class StockBasic(Base, TimestampMixin):
    """股票基础信息模型"""
    __tablename__ = 'stock_basic'
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), unique=True, nullable=False, index=True, comment='股票代码（带市场后缀）')
    symbol = Column(String(10), nullable=False, index=True, comment='股票代码')
    name = Column(String(50), nullable=False, comment='股票名称')
    area = Column(String(50), comment='地区')
    industry = Column(String(50), index=True, comment='行业')
    market = Column(String(10), comment='市场类型')
    list_date = Column(Date, index=True, comment='上市日期')
    delist_date = Column(Date, comment='退市日期')
    list_status = Column(String(1), default='L', index=True, comment='上市状态 (L上市, D退市, P暂停上市)')
    is_active = Column(Boolean, default=True, comment='是否有效')
    
    def __repr__(self):
        return f"<StockBasic(ts_code='{self.ts_code}', name='{self.name}')>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'ts_code': self.ts_code,
            'symbol': self.symbol,
            'name': self.name,
            'area': self.area,
            'industry': self.industry,
            'market': self.market,
            'list_date': self.list_date.isoformat() if self.list_date else None,
            'is_active': self.is_active,
        }


class StockDaily(Base):
    """日线行情模型"""
    __tablename__ = 'stock_daily'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    trade_date = Column(Date, nullable=False, index=True, comment='交易日期')
    open = Column(DECIMAL(10, 2), comment='开盘价')
    high = Column(DECIMAL(10, 2), comment='最高价')
    low = Column(DECIMAL(10, 2), comment='最低价')
    close = Column(DECIMAL(10, 2), comment='收盘价')
    pre_close = Column(DECIMAL(10, 2), comment='前收盘价')
    change_amount = Column(DECIMAL(10, 2), comment='涨跌额')
    change_pct = Column(DECIMAL(10, 4), comment='涨跌幅(%)')
    volume = Column(BigInteger, comment='成交量(手)')
    amount = Column(DECIMAL(20, 2), comment='成交额(千元)')
    turnover_rate = Column(DECIMAL(10, 4), comment='换手率(%)')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    
    def __repr__(self):
        return f"<StockDaily(ts_code='{self.ts_code}', date='{self.trade_date}', close={self.close})>"
    
    def to_dict(self):
        return {
            'id': self.id,
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.isoformat() if self.trade_date else None,
            'open': float(self.open) if self.open else None,
            'high': float(self.high) if self.high else None,
            'low': float(self.low) if self.low else None,
            'close': float(self.close) if self.close else None,
            'volume': self.volume,
            'amount': float(self.amount) if self.amount else None,
        }


class StockFinancial(Base, TimestampMixin):
    """财务指标模型"""
    __tablename__ = 'stock_financial'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    report_date = Column(Date, nullable=False, index=True, comment='报告期')
    total_revenue = Column(DECIMAL(20, 2), comment='营业总收入')
    net_profit = Column(DECIMAL(20, 2), comment='净利润')
    total_assets = Column(DECIMAL(20, 2), comment='总资产')
    total_liabilities = Column(DECIMAL(20, 2), comment='总负债')
    net_assets = Column(DECIMAL(20, 2), comment='净资产')
    roe = Column(DECIMAL(10, 4), comment='净资产收益率(%)')
    roa = Column(DECIMAL(10, 4), comment='总资产收益率(%)')
    gross_margin = Column(DECIMAL(10, 4), comment='毛利率(%)')
    net_margin = Column(DECIMAL(10, 4), comment='净利率(%)')
    debt_ratio = Column(DECIMAL(10, 4), comment='资产负债率(%)')
    current_ratio = Column(DECIMAL(10, 4), comment='流动比率')
    quick_ratio = Column(DECIMAL(10, 4), comment='速动比率')
    eps = Column(DECIMAL(10, 4), comment='每股收益')
    bps = Column(DECIMAL(10, 4), comment='每股净资产')
    
    def __repr__(self):
        return f"<StockFinancial(ts_code='{self.ts_code}', date='{self.report_date}')>"


class StockValuation(Base):
    """估值指标模型"""
    __tablename__ = 'stock_valuation'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    trade_date = Column(Date, nullable=False, index=True, comment='交易日期')
    pe = Column(DECIMAL(10, 4), index=True, comment='市盈率')
    pe_ttm = Column(DECIMAL(10, 4), comment='市盈率TTM')
    pb = Column(DECIMAL(10, 4), index=True, comment='市净率')
    ps = Column(DECIMAL(10, 4), comment='市销率')
    ps_ttm = Column(DECIMAL(10, 4), comment='市销率TTM')
    total_mv = Column(DECIMAL(20, 2), comment='总市值(万元)')
    circ_mv = Column(DECIMAL(20, 2), comment='流通市值(万元)')
    dividend_ratio = Column(DECIMAL(10, 4), comment='股息率(%)')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    
    def __repr__(self):
        return f"<StockValuation(ts_code='{self.ts_code}', pe={self.pe}, pb={self.pb})>"


class StockRealtime(Base):
    """实时行情模型"""
    __tablename__ = 'stock_realtime'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), nullable=False, unique=True, index=True, comment='股票代码')
    name = Column(String(50), comment='股票名称')
    price = Column(DECIMAL(10, 2), comment='最新价')
    open = Column(DECIMAL(10, 2), comment='今开')
    high = Column(DECIMAL(10, 2), comment='最高')
    low = Column(DECIMAL(10, 2), comment='最低')
    pre_close = Column(DECIMAL(10, 2), comment='昨收')
    change = Column(DECIMAL(10, 2), comment='涨跌额')
    pct_change = Column(DECIMAL(10, 4), comment='涨跌幅(%)')
    volume = Column(BigInteger, comment='成交量')
    amount = Column(DECIMAL(20, 2), comment='成交额')
    amplitude = Column(DECIMAL(10, 4), comment='振幅(%)')
    turnover_rate = Column(DECIMAL(10, 4), comment='换手率(%)')
    volume_ratio = Column(DECIMAL(10, 4), comment='量比')
    pe = Column(DECIMAL(10, 4), comment='市盈率')
    pb = Column(DECIMAL(10, 4), comment='市净率')
    total_mv = Column(DECIMAL(20, 2), comment='总市值(万元)')
    circ_mv = Column(DECIMAL(20, 2), comment='流通市值(万元)')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment='更新时间')
    
    def __repr__(self):
        return f"<StockRealtime(ts_code='{self.ts_code}', price={self.price})>"
    
    def to_dict(self):
        return {
            'ts_code': self.ts_code,
            'name': self.name,
            'price': float(self.price) if self.price else 0,
            'open': float(self.open) if self.open else 0,
            'high': float(self.high) if self.high else 0,
            'low': float(self.low) if self.low else 0,
            'pre_close': float(self.pre_close) if self.pre_close else 0,
            'change': float(self.change) if self.change else 0,
            'pct_change': float(self.pct_change) if self.pct_change else 0,
            'volume': self.volume or 0,
            'amount': float(self.amount) if self.amount else 0,
            'amplitude': float(self.amplitude) if self.amplitude else 0,
            'turnover_rate': float(self.turnover_rate) if self.turnover_rate else 0,
            'volume_ratio': float(self.volume_ratio) if self.volume_ratio else 1,
            'pe': float(self.pe) if self.pe else 0,
            'pb': float(self.pb) if self.pb else 0,
            'total_mv': float(self.total_mv) if self.total_mv else 0,
            'circ_mv': float(self.circ_mv) if self.circ_mv else 0,
        }


class StockIntraday(Base):
    """分时行情模型(分钟级)"""
    __tablename__ = 'stock_intraday'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='自增ID')
    ts_code = Column(String(20), nullable=False, index=True, comment='股票代码')
    trade_date = Column(Date, nullable=False, index=True, comment='交易日期')
    trade_time = Column(DateTime, nullable=False, index=True, comment='交易时间')
    price = Column(DECIMAL(10, 2), comment='成交价')
    avg_price = Column(DECIMAL(10, 2), comment='均价')
    volume = Column(BigInteger, comment='成交量')
    amount = Column(DECIMAL(20, 2), comment='成交额')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    
    def __repr__(self):
        return f"<StockIntraday(ts_code='{self.ts_code}', time='{self.trade_time}', price={self.price})>"
    
    def to_dict(self):
        return {
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.isoformat() if self.trade_date else None,
            'time': self.trade_time.strftime('%H:%M') if self.trade_time else None,
            'datetime': self.trade_time.isoformat() if self.trade_time else None,
            'price': float(self.price) if self.price else 0,
            'avg_price': float(self.avg_price) if self.avg_price else 0,
            'volume': self.volume or 0,
            'amount': float(self.amount) if self.amount else 0,
        }


__all__ = ['StockBasic', 'StockDaily', 'StockFinancial', 'StockValuation', 'StockRealtime', 'StockIntraday']
