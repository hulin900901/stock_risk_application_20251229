"""
服务层 - 业务逻辑处理
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from decimal import Decimal
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.data.data_manager import DataManager
from src.strategies.strategy_factory import StrategyFactory
from src.backtest.backtest_engine import BacktestEngine, BacktestConfig
from src.risk.risk_checker import RiskChecker
from src.risk.position_manager import PositionManager
from config_loader import get_config


class DatabaseService:
    """数据库服务"""
    
    def __init__(self):
        config = get_config()
        self.engine = create_engine(config.get_mysql_url())
        Session = sessionmaker(bind=self.engine)
        self.session = Session()
    
    def execute_query(self, query: str, params: dict = None):
        """执行查询"""
        try:
            result = self.session.execute(text(query), params or {})
            self.session.commit()
            return result
        except Exception as e:
            self.session.rollback()
            raise e
    
    def fetch_all(self, query: str, params: dict = None) -> List[Dict]:
        """获取所有结果"""
        result = self.execute_query(query, params)
        columns = result.keys()
        return [dict(zip(columns, row)) for row in result.fetchall()]
    
    def fetch_one(self, query: str, params: dict = None) -> Optional[Dict]:
        """获取单条结果"""
        result = self.execute_query(query, params)
        row = result.fetchone()
        if row:
            columns = result.keys()
            return dict(zip(columns, row))
        return None
    
    def close(self):
        """关闭连接"""
        self.session.close()


class StrategyService:
    """策略服务"""
    
    def __init__(self):
        self.db = DatabaseService()
    
    def create_strategy(self, user_id: int, data: Dict) -> Dict:
        """创建策略"""
        query = """
        INSERT INTO strategies (user_id, name, type, parameters, description, status, created_at, updated_at)
        VALUES (:user_id, :name, :strategy_type, :parameters, :description, :status, NOW(), NOW())
        """
        import json
        params = {
            'user_id': user_id,
            'name': data['name'],
            'strategy_type': data['strategy_type'],
            'parameters': json.dumps(data['parameters']),
            'description': data.get('description', ''),
            'status': data.get('status', 'testing')
        }
        result = self.db.execute_query(query, params)
        strategy_id = result.lastrowid
        
        return self.get_strategy(strategy_id)
    
    def get_strategy(self, strategy_id: int) -> Optional[Dict]:
        """获取策略详情"""
        query = "SELECT * FROM strategies WHERE id = :id"
        strategy = self.db.fetch_one(query, {'id': strategy_id})
        if strategy:
            if strategy.get('parameters'):
                import json
                try:
                    strategy['parameters'] = json.loads(strategy['parameters'])
                except (TypeError, ValueError):
                    pass
            # Map 'type' to 'strategy_type' for compatibility
            strategy['strategy_type'] = strategy['type']
        return strategy
    
    def list_strategies(self, user_id: int = None, status: str = None, show_all: bool = False) -> List[Dict]:
        """
        获取策略列表
        
        Args:
            user_id: 用户ID，如果为None且show_all=False，则必须提供
            status: 策略状态过滤
            show_all: 是否显示所有用户的策略（仅管理员）
        """
        query = "SELECT * FROM strategies WHERE 1=1"
        params = {}
        
        # 必须按用户过滤，除非显式请求显示全部
        if not show_all:
            if user_id is None:
                # 如果没有提供user_id且不是管理员查询，返回空
                return []
            query += " AND user_id = :user_id"
            params['user_id'] = user_id
        
        if status:
            query += " AND status = :status"
            params['status'] = status
        
        query += " ORDER BY created_at DESC"
        
        strategies = self.db.fetch_all(query, params)
        import json
        for strategy in strategies:
            if strategy.get('parameters'):
                try:
                    strategy['parameters'] = json.loads(strategy['parameters'])
                except (TypeError, ValueError):
                    pass
            # Map 'type' to 'strategy_type' for compatibility
            strategy['strategy_type'] = strategy['type']
        return strategies
    
    def update_strategy(self, strategy_id: int, data: Dict) -> Optional[Dict]:
        """更新策略"""
        import json
        update_fields = []
        params = {'id': strategy_id}
        
        if 'name' in data:
            update_fields.append("name = :name")
            params['name'] = data['name']
        
        if 'parameters' in data:
            update_fields.append("parameters = :parameters")
            params['parameters'] = json.dumps(data['parameters'])
        
        if 'description' in data:
            update_fields.append("description = :description")
            params['description'] = data['description']
        
        if 'status' in data:
            update_fields.append("status = :status")
            params['status'] = data['status']
        
        if update_fields:
            update_fields.append("updated_at = NOW()")
            query = f"UPDATE strategies SET {', '.join(update_fields)} WHERE id = :id"
            self.db.execute_query(query, params)
        
        return self.get_strategy(strategy_id)
    
    def delete_strategy(self, strategy_id: int) -> bool:
        """删除策略"""
        query = "DELETE FROM strategies WHERE id = :id"
        self.db.execute_query(query, {'id': strategy_id})
        return True


class BacktestService:
    """回测服务"""
    
    def __init__(self):
        self.db = DatabaseService()
        self.data_manager = DataManager()
        self.strategy_service = StrategyService()
    
    def create_backtest(self, user_id: int, data: Dict) -> Dict:
        """创建回测任务"""
        # 确保用户存在（使用 Django signal 自动同步，这里不需要手动检查）
        # 创建临时策略或使用已有策略
        if 'strategy_id' in data:
            strategy = self.strategy_service.get_strategy(data['strategy_id'])
        else:
            # 创建临时策略
            strategy_data = {
                'name': f"{data['strategy_type']} Backtest",
                'strategy_type': data['strategy_type'],
                'parameters': data.get('parameters', {}),
                'status': 'testing'
            }
            strategy = self.strategy_service.create_strategy(user_id, strategy_data)
        
        # 插入回测记录
        query = """
        INSERT INTO backtest_records 
        (strategy_id, user_id, start_date, end_date, initial_cash, status, created_at)
        VALUES (:strategy_id, :user_id, :start_date, :end_date, :initial_cash, 'pending', NOW())
        """
        params = {
            'strategy_id': strategy['id'],
            'user_id': user_id,
            'start_date': data['start_date'],
            'end_date': data['end_date'],
            'initial_cash': data.get('initial_cash', 100000)
        }
        result = self.db.execute_query(query, params)
        backtest_id = result.lastrowid
        
        # 执行回测
        try:
            result = self.run_backtest(backtest_id, data)
            return result
        except Exception as e:
            # 更新状态为失败
            self.db.execute_query(
                "UPDATE backtest_records SET status = 'failed' WHERE id = :id",
                {'id': backtest_id}
            )
            raise e
    
    def run_backtest(self, backtest_id: int, data: Dict) -> Dict:
        """执行回测"""
        # 更新状态为运行中
        self.db.execute_query(
            "UPDATE backtest_records SET status = 'running' WHERE id = :id",
            {'id': backtest_id}
        )
        
        # 转换日期格式
        from datetime import date as date_type
        start_date = data['start_date']
        end_date = data['end_date']
        
        # 处理字符串
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        # 处理 datetime 对象
        if isinstance(start_date, datetime):
            start_date = start_date.date()
        if isinstance(end_date, datetime):
            end_date = end_date.date()
        
        # 现在 start_date 和 end_date 都是 date 对象
        # 获取数据
        stock_data = {}
        for ts_code in data['ts_codes']:
            df = self.data_manager.get_stock_daily(
                ts_code,
                start_date.strftime('%Y%m%d'),
                end_date.strftime('%Y%m%d')
            )
            if df is not None and not df.empty:
                stock_data[ts_code] = df
        
        # 检查是否获取到数据
        if not stock_data:
            raise ValueError(f"无法获取股票 {data['ts_codes']} 在 {start_date} 至 {end_date} 期间的数据")
        
        # 创建策略实例
        strategy_type = data['strategy_type']
        parameters = data.get('parameters', {})
        
        try:
            strategy = StrategyFactory.create_strategy(strategy_type, **parameters)
        except ValueError:
            available_strategies = StrategyFactory.list_strategies()
            raise ValueError(f"Unknown strategy type: {strategy_type}. Available: {', '.join(available_strategies)}")
        
        # 运行回测
        config = BacktestConfig(initial_cash=float(data.get('initial_cash', 100000)))
        engine = BacktestEngine(strategy, config)
        # BacktestEngine.run 期望字符串格式的日期
        result = engine.run(
            stock_data, 
            start_date.strftime('%Y%m%d'), 
            end_date.strftime('%Y%m%d')
        )
        
        # 更新回测记录
        metrics = result['metrics']
        update_query = """
        UPDATE backtest_records SET
            final_value = :final_value,
            total_return = :total_return,
            annual_return = :annual_return,
            sharpe_ratio = :sharpe_ratio,
            max_drawdown = :max_drawdown,
            win_rate = :win_rate,
            total_trades = :total_trades,
            status = 'completed'
        WHERE id = :id
        """
        self.db.execute_query(update_query, {
            'id': backtest_id,
            'final_value': metrics['final_value'],
            'total_return': metrics['total_return'],
            'annual_return': metrics['annual_return'],
            'sharpe_ratio': metrics.get('sharpe_ratio', 0),
            'max_drawdown': metrics['max_drawdown'],
            'win_rate': metrics['win_rate'],
            'total_trades': len(result['trades'])
        })
        
        # 转换 Trade 对象为字典并计算盈亏
        trades_data = []
        buy_trades = {}
        profit_loss_list = []
        
        for trade in result['trades'][:100]:  # 限制返回前100条交易
            trade_dict = {
                'date': trade.timestamp.strftime('%Y-%m-%d') if hasattr(trade.timestamp, 'strftime') else str(trade.timestamp),
                'symbol': trade.ts_code,
                'action': trade.signal,
                'price': float(trade.price),
                'amount': trade.quantity,
                'profit_loss': 0
            }
            
            # 计算盈亏（配对买卖）
            if trade.signal == 'buy':
                if trade.ts_code not in buy_trades:
                    buy_trades[trade.ts_code] = []
                buy_trades[trade.ts_code].append(trade)
            elif trade.signal == 'sell' and trade.ts_code in buy_trades and buy_trades[trade.ts_code]:
                buy_trade = buy_trades[trade.ts_code].pop(0)
                profit_loss = (trade.price - buy_trade.price) * trade.quantity - trade.commission - trade.tax - buy_trade.commission
                trade_dict['profit_loss'] = float(profit_loss)
                profit_loss_list.append(profit_loss)
            
            trades_data.append(trade_dict)
        
        # 计算盈亏统计
        total_profit_loss = sum(profit_loss_list) if profit_loss_list else 0
        max_profit = max(profit_loss_list) if profit_loss_list else 0
        max_loss = min(profit_loss_list) if profit_loss_list else 0
        avg_profit_loss = total_profit_loss / len(profit_loss_list) if profit_loss_list else 0
        
        # 添加额外指标
        metrics['total_profit_loss'] = total_profit_loss
        metrics['max_profit'] = max_profit
        metrics['max_loss'] = max_loss
        metrics['avg_profit_loss'] = avg_profit_loss
        metrics['profit_trades'] = len([p for p in profit_loss_list if p > 0])
        metrics['loss_trades'] = len([p for p in profit_loss_list if p < 0])
        
        return {
            'backtest_id': backtest_id,
            'status': 'completed',
            'metrics': metrics,
            'trades': trades_data
        }
    
    def get_backtest(self, backtest_id: int) -> Optional[Dict]:
        """获取回测详情"""
        query = "SELECT * FROM backtest_records WHERE id = :id"
        return self.db.fetch_one(query, {'id': backtest_id})
    
    def list_backtests(self, user_id: int = None, strategy_id: int = None, show_all: bool = False) -> List[Dict]:
        """
        获取回测列表
        
        Args:
            user_id: 用户ID，必须提供除非show_all=True
            strategy_id: 策略ID过滤
            show_all: 是否显示所有用户的回测（仅管理员）
        """
        query = "SELECT * FROM backtest_records WHERE 1=1"
        params = {}
        
        # 必须按用户过滤，除非显式请求显示全部
        if not show_all:
            if user_id is None:
                return []
            query += " AND user_id = :user_id"
            params['user_id'] = user_id
        
        if strategy_id:
            query += " AND strategy_id = :strategy_id"
            params['strategy_id'] = strategy_id
        
        query += " ORDER BY created_at DESC LIMIT 100"
        
        return self.db.fetch_all(query, params)


class TradingService:
    """交易服务"""
    
    def __init__(self):
        self.db = DatabaseService()
        self.risk_checker = RiskChecker()
        self.position_manager = PositionManager()
    
    def create_order(self, strategy_id: int, data: Dict) -> Dict:
        """创建订单"""
        # 风险检查
        order_data = {
            'ts_code': data['ts_code'],
            'signal': data['order_type'],
            'quantity': data['quantity'],
            'price': float(data['price'])
        }
        
        # 获取账户信息
        account = self._get_account_info(strategy_id)
        
        check_result = self.risk_checker.check_order(order_data, account)
        
        if not check_result.passed:
            return {
                'error': 'Risk check failed',
                'messages': check_result.messages,
                'status': 'rejected'
            }
        
        # 创建订单
        amount = float(data['price']) * data['quantity']
        query = """
        INSERT INTO trade_orders 
        (strategy_id, ts_code, order_type, price, quantity, amount, status, created_at)
        VALUES (:strategy_id, :ts_code, :order_type, :price, :quantity, :amount, 'pending', NOW())
        """
        params = {
            'strategy_id': strategy_id,
            'ts_code': data['ts_code'],
            'order_type': data['order_type'],
            'price': data['price'],
            'quantity': data['quantity'],
            'amount': amount
        }
        result = self.db.execute_query(query, params)
        order_id = result.lastrowid
        
        # 自动执行订单(模拟)
        self._execute_order(order_id, strategy_id, data)
        
        return self.get_order(order_id)
    
    def _get_account_info(self, strategy_id: int) -> Dict:
        """获取账户信息"""
        # 获取策略当前资金和持仓
        query = """
        SELECT 
            COALESCE(SUM(quantity * current_price), 0) as position_value
        FROM positions
        WHERE strategy_id = :strategy_id
        """
        result = self.db.fetch_one(query, {'strategy_id': strategy_id})
        position_value = float(result['position_value']) if result else 0
        
        # 简化处理，假设初始资金10万
        total_value = 100000 + position_value
        cash = total_value - position_value
        
        return {
            'cash': cash,
            'total_value': total_value,
            'position_value': position_value
        }
    
    def _execute_order(self, order_id: int, strategy_id: int, data: Dict):
        """执行订单"""
        # 更新订单状态
        self.db.execute_query(
            "UPDATE trade_orders SET status = 'filled', filled_at = NOW() WHERE id = :id",
            {'id': order_id}
        )
        
        # 更新持仓
        if data['order_type'] == 'buy':
            self._add_position(strategy_id, data)
        else:
            self._reduce_position(strategy_id, data)
    
    def _add_position(self, strategy_id: int, data: Dict):
        """增加持仓"""
        # 检查是否已有持仓
        query = "SELECT * FROM positions WHERE strategy_id = :strategy_id AND ts_code = :ts_code"
        position = self.db.fetch_one(query, {
            'strategy_id': strategy_id,
            'ts_code': data['ts_code']
        })
        
        if position:
            # 更新持仓
            new_quantity = position['quantity'] + data['quantity']
            new_cost = (position['cost_price'] * position['quantity'] + 
                       float(data['price']) * data['quantity']) / new_quantity
            
            update_query = """
            UPDATE positions SET
                quantity = :quantity,
                cost_price = :cost_price,
                current_price = :current_price,
                updated_at = NOW()
            WHERE id = :id
            """
            self.db.execute_query(update_query, {
                'id': position['id'],
                'quantity': new_quantity,
                'cost_price': new_cost,
                'current_price': data['price']
            })
        else:
            # 创建新持仓
            insert_query = """
            INSERT INTO positions
            (strategy_id, ts_code, quantity, cost_price, current_price, updated_at)
            VALUES (:strategy_id, :ts_code, :quantity, :cost_price, :current_price, NOW())
            """
            self.db.execute_query(insert_query, {
                'strategy_id': strategy_id,
                'ts_code': data['ts_code'],
                'quantity': data['quantity'],
                'cost_price': data['price'],
                'current_price': data['price']
            })
    
    def _reduce_position(self, strategy_id: int, data: Dict):
        """减少持仓"""
        query = "SELECT * FROM positions WHERE strategy_id = :strategy_id AND ts_code = :ts_code"
        position = self.db.fetch_one(query, {
            'strategy_id': strategy_id,
            'ts_code': data['ts_code']
        })
        
        if position:
            new_quantity = position['quantity'] - data['quantity']
            if new_quantity <= 0:
                # 删除持仓
                self.db.execute_query(
                    "DELETE FROM positions WHERE id = :id",
                    {'id': position['id']}
                )
            else:
                # 更新持仓
                self.db.execute_query(
                    "UPDATE positions SET quantity = :quantity, current_price = :current_price, updated_at = NOW() WHERE id = :id",
                    {'id': position['id'], 'quantity': new_quantity, 'current_price': data['price']}
                )
    
    def get_order(self, order_id: int) -> Optional[Dict]:
        """获取订单详情"""
        query = "SELECT * FROM trade_orders WHERE id = :id"
        return self.db.fetch_one(query, {'id': order_id})
    
    def list_orders(self, strategy_id: int = None, status: str = None) -> List[Dict]:
        """获取订单列表"""
        query = "SELECT * FROM trade_orders WHERE 1=1"
        params = {}
        
        if strategy_id:
            query += " AND strategy_id = :strategy_id"
            params['strategy_id'] = strategy_id
        
        if status:
            query += " AND status = :status"
            params['status'] = status
        
        query += " ORDER BY created_at DESC LIMIT 100"
        
        return self.db.fetch_all(query, params)
    
    def get_positions(self, strategy_id: int) -> List[Dict]:
        """获取持仓列表"""
        query = """
        SELECT 
            p.*,
            (p.quantity * p.current_price) as market_value,
            (p.quantity * (p.current_price - p.cost_price)) as profit_loss,
            ((p.current_price - p.cost_price) / p.cost_price) as profit_loss_pct
        FROM positions p
        WHERE strategy_id = :strategy_id
        """
        return self.db.fetch_all(query, {'strategy_id': strategy_id})
    
    def get_position_summary(self, strategy_id: int) -> Dict:
        """获取持仓汇总"""
        positions = self.get_positions(strategy_id)
        
        total_market_value = sum(float(p['market_value']) for p in positions)
        total_profit_loss = sum(float(p['profit_loss']) for p in positions)
        
        # 简化处理
        cash = 100000 - total_market_value
        total_value = cash + total_market_value
        
        return {
            'total_value': total_value,
            'cash': cash,
            'market_value': total_market_value,
            'profit_loss': total_profit_loss,
            'position_count': len(positions),
            'positions': positions
        }


class PerformanceService:
    """绩效服务"""
    
    def __init__(self):
        self.db = DatabaseService()
    
    def record_performance(self, strategy_id: int, date: datetime, metrics: Dict):
        """记录绩效"""
        query = """
        INSERT INTO strategy_performance
        (strategy_id, date, total_value, cash, position_value, 
         daily_return, cumulative_return, sharpe_ratio, max_drawdown)
        VALUES (:strategy_id, :date, :total_value, :cash, :position_value,
                :daily_return, :cumulative_return, :sharpe_ratio, :max_drawdown)
        """
        self.db.execute_query(query, {
            'strategy_id': strategy_id,
            'date': date,
            'total_value': metrics['total_value'],
            'cash': metrics['cash'],
            'position_value': metrics['position_value'],
            'daily_return': metrics['daily_return'],
            'cumulative_return': metrics['cumulative_return'],
            'sharpe_ratio': metrics.get('sharpe_ratio', 0),
            'max_drawdown': metrics.get('max_drawdown', 0)
        })
    
    def get_performance_history(self, strategy_id: int, 
                                start_date: datetime = None,
                                end_date: datetime = None) -> List[Dict]:
        """获取绩效历史"""
        query = "SELECT * FROM strategy_performance WHERE strategy_id = :strategy_id"
        params = {'strategy_id': strategy_id}
        
        if start_date:
            query += " AND date >= :start_date"
            params['start_date'] = start_date
        
        if end_date:
            query += " AND date <= :end_date"
            params['end_date'] = end_date
        
        query += " ORDER BY date ASC"
        
        return self.db.fetch_all(query, params)
    
    def get_strategy_summary(self, strategy_id: int) -> Dict:
        """获取策略汇总"""
        # 获取最新绩效
        query = """
        SELECT * FROM strategy_performance
        WHERE strategy_id = :strategy_id
        ORDER BY date DESC LIMIT 1
        """
        latest = self.db.fetch_one(query, {'strategy_id': strategy_id})
        
        if not latest:
            return {
                'strategy_id': strategy_id,
                'total_value': 0,
                'total_return': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0
            }
        
        return {
            'strategy_id': strategy_id,
            'total_value': latest['total_value'],
            'total_return': latest['cumulative_return'],
            'sharpe_ratio': latest['sharpe_ratio'],
            'max_drawdown': latest['max_drawdown']
        }
