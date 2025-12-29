"""
数据持久化服务
负责将从API获取的数据保存到MySQL数据库
"""

import pandas as pd
from datetime import datetime
from typing import Optional, List
from sqlalchemy.dialects.mysql import insert
from sqlalchemy import and_

from src.utils.logger import logger
from src.utils.database import DatabaseManager
from src.models.stock import StockBasic, StockDaily, StockRealtime, StockIntraday


class DataPersistence:
    """数据持久化服务类"""
    
    def __init__(self):
        self.db = DatabaseManager()
    
    def save_stock_list(self, df: pd.DataFrame) -> int:
        """
        保存股票基本信息到数据库
        
        Args:
            df: 股票列表DataFrame
            
        Returns:
            int: 成功保存的记录数
        """
        if df is None or df.empty:
            return 0
        
        try:
            with self.db.mysql_session() as session:
                saved_count = 0
                
                for _, row in df.iterrows():
                    try:
                        # 使用ON DUPLICATE KEY UPDATE
                        stmt = insert(StockBasic).values(
                            ts_code=row.get('ts_code'),
                            symbol=row.get('symbol'),
                            name=row.get('name'),
                            area=row.get('area'),
                            industry=row.get('industry'),
                            market=row.get('market'),
                            list_date=pd.to_datetime(row.get('list_date')) if row.get('list_date') else None,
                            delist_date=pd.to_datetime(row.get('delist_date')) if row.get('delist_date') else None,
                            list_status=row.get('list_status', 'L'),
                            is_active=row.get('is_active', True)
                        )
                        
                        # ON DUPLICATE KEY UPDATE
                        stmt = stmt.on_duplicate_key_update(
                            name=stmt.inserted.name,
                            area=stmt.inserted.area,
                            industry=stmt.inserted.industry,
                            market=stmt.inserted.market,
                            list_date=stmt.inserted.list_date,
                            delist_date=stmt.inserted.delist_date,
                            list_status=stmt.inserted.list_status,
                            is_active=stmt.inserted.is_active,
                            updated_at=datetime.now()
                        )
                        
                        session.execute(stmt)
                        saved_count += 1
                        
                    except Exception as e:
                        logger.debug(f"保存股票 {row.get('ts_code')} 失败: {e}")
                        continue
                
                session.commit()
                logger.info(f"成功保存 {saved_count}/{len(df)} 只股票基本信息到数据库")
                return saved_count
                
        except Exception as e:
            logger.error(f"批量保存股票列表失败: {e}")
            return 0
    
    def save_daily_data(self, df: pd.DataFrame, ts_code: str) -> int:
        """
        保存日线数据到数据库
        
        Args:
            df: 日线数据DataFrame
            ts_code: 股票代码
            
        Returns:
            int: 成功保存的记录数
        """
        if df is None or df.empty:
            return 0
        
        try:
            with self.db.mysql_session() as session:
                saved_count = 0
                
                for _, row in df.iterrows():
                    try:
                        stmt = insert(StockDaily).values(
                            ts_code=ts_code,
                            trade_date=pd.to_datetime(row.get('trade_date')),
                            open=row.get('open'),
                            high=row.get('high'),
                            low=row.get('low'),
                            close=row.get('close'),
                            pre_close=row.get('pre_close'),
                            change_amount=row.get('change'),
                            change_pct=row.get('pct_chg'),
                            volume=row.get('vol'),
                            amount=row.get('amount'),
                            turnover_rate=row.get('turnover_rate')
                        )
                        
                        # ON DUPLICATE KEY UPDATE (假设有唯一键：ts_code + trade_date)
                        stmt = stmt.on_duplicate_key_update(
                            open=stmt.inserted.open,
                            high=stmt.inserted.high,
                            low=stmt.inserted.low,
                            close=stmt.inserted.close,
                            pre_close=stmt.inserted.pre_close,
                            change_amount=stmt.inserted.change_amount,
                            change_pct=stmt.inserted.change_pct,
                            volume=stmt.inserted.volume,
                            amount=stmt.inserted.amount,
                            turnover_rate=stmt.inserted.turnover_rate
                        )
                        
                        session.execute(stmt)
                        saved_count += 1
                        
                    except Exception as e:
                        logger.debug(f"保存日线数据失败 {ts_code} {row.get('trade_date')}: {e}")
                        continue
                
                session.commit()
                logger.info(f"成功保存 {saved_count}/{len(df)} 条日线数据 [{ts_code}]")
                return saved_count
                
        except Exception as e:
            logger.error(f"批量保存日线数据失败 [{ts_code}]: {e}")
            return 0
    
    def save_realtime_data(self, df: pd.DataFrame) -> int:
        """
        保存实时行情数据到数据库
        
        Args:
            df: 实时行情DataFrame
            
        Returns:
            int: 成功保存的记录数
        """
        if df is None or df.empty:
            return 0
        
        try:
            with self.db.mysql_session() as session:
                saved_count = 0
                
                for _, row in df.iterrows():
                    try:
                        stmt = insert(StockRealtime).values(
                            ts_code=row.get('ts_code'),
                            name=row.get('name'),
                            price=row.get('price'),
                            open=row.get('open'),
                            high=row.get('high'),
                            low=row.get('low'),
                            pre_close=row.get('pre_close'),
                            change=row.get('change'),
                            pct_change=row.get('pct_change') or row.get('pct_chg'),
                            volume=row.get('volume') or row.get('vol'),
                            amount=row.get('amount'),
                            amplitude=row.get('amplitude'),
                            turnover_rate=row.get('turnover_rate'),
                            volume_ratio=row.get('volume_ratio'),
                            pe=row.get('pe') or row.get('pe_ttm'),
                            pb=row.get('pb'),
                            total_mv=row.get('total_mv'),
                            circ_mv=row.get('circ_mv'),
                            updated_at=datetime.now()
                        )
                        
                        # ON DUPLICATE KEY UPDATE
                        stmt = stmt.on_duplicate_key_update(
                            name=stmt.inserted.name,
                            price=stmt.inserted.price,
                            open=stmt.inserted.open,
                            high=stmt.inserted.high,
                            low=stmt.inserted.low,
                            pre_close=stmt.inserted.pre_close,
                            change=stmt.inserted.change,
                            pct_change=stmt.inserted.pct_change,
                            volume=stmt.inserted.volume,
                            amount=stmt.inserted.amount,
                            amplitude=stmt.inserted.amplitude,
                            turnover_rate=stmt.inserted.turnover_rate,
                            volume_ratio=stmt.inserted.volume_ratio,
                            pe=stmt.inserted.pe,
                            pb=stmt.inserted.pb,
                            total_mv=stmt.inserted.total_mv,
                            circ_mv=stmt.inserted.circ_mv,
                            updated_at=datetime.now()
                        )
                        
                        session.execute(stmt)
                        saved_count += 1
                        
                    except Exception as e:
                        logger.debug(f"保存实时行情失败 {row.get('ts_code')}: {e}")
                        continue
                
                session.commit()
                logger.info(f"成功保存 {saved_count}/{len(df)} 条实时行情数据")
                return saved_count
                
        except Exception as e:
            logger.error(f"批量保存实时行情失败: {e}")
            return 0
    
    def save_intraday_data(self, df: pd.DataFrame, ts_code: str, trade_date: str) -> int:
        """
        保存分时数据到数据库
        
        Args:
            df: 分时数据DataFrame
            ts_code: 股票代码
            trade_date: 交易日期
            
        Returns:
            int: 成功保存的记录数
        """
        if df is None or df.empty:
            return 0
        
        try:
            with self.db.mysql_session() as session:
                saved_count = 0
                trade_date_obj = pd.to_datetime(trade_date).date()
                
                for _, row in df.iterrows():
                    try:
                        # 从时间字符串构建完整的datetime
                        time_str = row.get('时间') or row.get('time')
                        if not time_str:
                            continue
                        
                        # 解析时间
                        if isinstance(time_str, str):
                            if len(time_str) == 5:  # HH:MM
                                trade_datetime = datetime.strptime(f"{trade_date} {time_str}", "%Y-%m-%d %H:%M")
                            else:  # 完整datetime字符串
                                trade_datetime = pd.to_datetime(time_str)
                        else:
                            trade_datetime = time_str
                        
                        stmt = insert(StockIntraday).values(
                            ts_code=ts_code,
                            trade_date=trade_date_obj,
                            trade_time=trade_datetime,
                            price=row.get('收盘') or row.get('price'),
                            avg_price=row.get('均价') or row.get('avg_price'),
                            volume=row.get('成交量') or row.get('volume'),
                            amount=row.get('成交额') or row.get('amount')
                        )
                        
                        # ON DUPLICATE KEY UPDATE
                        stmt = stmt.on_duplicate_key_update(
                            price=stmt.inserted.price,
                            avg_price=stmt.inserted.avg_price,
                            volume=stmt.inserted.volume,
                            amount=stmt.inserted.amount
                        )
                        
                        session.execute(stmt)
                        saved_count += 1
                        
                    except Exception as e:
                        logger.debug(f"保存分时数据失败 {ts_code}: {e}")
                        continue
                
                session.commit()
                logger.info(f"成功保存 {saved_count}/{len(df)} 条分时数据 [{ts_code}] {trade_date}")
                return saved_count
                
        except Exception as e:
            logger.error(f"批量保存分时数据失败 [{ts_code}]: {e}")
            return 0
    
    def get_daily_from_db(self, ts_code: str, start_date: str = None, end_date: str = None) -> Optional[pd.DataFrame]:
        """
        从数据库读取日线数据
        
        Args:
            ts_code: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            DataFrame or None
        """
        try:
            with self.db.mysql_session() as session:
                query = session.query(StockDaily).filter(StockDaily.ts_code == ts_code)
                
                if start_date:
                    query = query.filter(StockDaily.trade_date >= pd.to_datetime(start_date))
                if end_date:
                    query = query.filter(StockDaily.trade_date <= pd.to_datetime(end_date))
                
                query = query.order_by(StockDaily.trade_date.desc())
                
                results = query.all()
                
                if not results:
                    return None
                
                data = [r.to_dict() for r in results]
                df = pd.DataFrame(data)
                logger.info(f"从数据库读取 {len(df)} 条日线数据 [{ts_code}]")
                return df
                
        except Exception as e:
            logger.debug(f"从数据库读取日线数据失败 [{ts_code}]: {e}")
            return None
    
    def get_realtime_from_db(self, ts_codes: List[str] = None) -> Optional[pd.DataFrame]:
        """
        从数据库读取实时行情
        
        Args:
            ts_codes: 股票代码列表，None表示全部
            
        Returns:
            DataFrame or None
        """
        try:
            with self.db.mysql_session() as session:
                query = session.query(StockRealtime)
                
                if ts_codes:
                    query = query.filter(StockRealtime.ts_code.in_(ts_codes))
                
                # 只返回今天更新的数据
                query = query.filter(StockRealtime.updated_at >= datetime.now().date())
                
                results = query.all()
                
                if not results:
                    return None
                
                data = [r.to_dict() for r in results]
                df = pd.DataFrame(data)
                logger.info(f"从数据库读取 {len(df)} 条实时行情数据")
                return df
                
        except Exception as e:
            logger.debug(f"从数据库读取实时行情失败: {e}")
            return None
    
    def get_intraday_from_db(self, ts_code: str, trade_date: str) -> Optional[pd.DataFrame]:
        """从数据库读取分时数据"""
        try:
            query = """
                SELECT ts_code, trade_date, 
                       DATE_FORMAT(trade_time, '%%H:%%i') as time,
                       trade_time,
                       price, avg_price, volume, amount
                FROM stock_intraday
                WHERE ts_code = %s AND trade_date = %s
                ORDER BY trade_time ASC
            """
            # 使用原生数据库连接
            connection = self.db.mysql_engine.raw_connection()
            try:
                cursor = connection.cursor()
                cursor.execute(query, (ts_code, trade_date))
                rows = cursor.fetchall()
                cursor.close()

                if not rows:
                    return None

                # 转换为DataFrame
                df = pd.DataFrame(rows, columns=[
                    'ts_code', 'trade_date', 'time', 'trade_time',
                    'price', 'avg_price', 'volume', 'amount'
                ])
                logger.info(f"从数据库读取 {len(df)} 条分时数据 [{ts_code}] {trade_date}")
                return df
            finally:
                connection.close()
        except Exception as e:
            logger.debug(f"从数据库读取分时数据失败 [{ts_code}]: {e}")
            return None


# 创建全局实例
data_persistence = DataPersistence()

__all__ = ['DataPersistence', 'data_persistence']
