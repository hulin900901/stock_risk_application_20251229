"""
数据模型模块
"""

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, Text, Date, BigInteger, JSON
from sqlalchemy.sql import func
from datetime import datetime

# 创建基类
Base = declarative_base()


class TimestampMixin:
    """时间戳混入类"""
    created_at = Column(DateTime, default=func.now(), nullable=False, comment='创建时间')
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False, comment='更新时间')


class User(Base, TimestampMixin):
    """用户模型"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='用户ID')
    username = Column(String(50), unique=True, nullable=False, comment='用户名')
    email = Column(String(100), unique=True, nullable=False, comment='邮箱')
    password_hash = Column(String(255), nullable=False, comment='密码哈希')
    is_active = Column(Boolean, default=True, comment='是否激活')
    is_admin = Column(Boolean, default=False, comment='是否管理员')
    last_login = Column(DateTime, comment='最后登录时间')
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}')>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


from .stock import StockBasic, StockDaily, StockFinancial, StockValuation
from .strategy import Strategy, BacktestRecord, TradeOrder, Position, StrategyPerformance, AlertRecord

__all__ = [
    'Base', 'TimestampMixin', 'User',
    'StockBasic', 'StockDaily', 'StockFinancial', 'StockValuation',
    'Strategy', 'BacktestRecord', 'TradeOrder', 'Position', 'StrategyPerformance', 'AlertRecord'
]
