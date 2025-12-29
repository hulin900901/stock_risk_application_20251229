"""
增强的数据管理器 - 集成数据持久化功能
将从API获取的所有数据自动保存到MySQL数据库
"""

import pandas as pd
from typing import Optional, List, Union
from datetime import datetime

from src.data.data_manager import DataManager as BaseDataManager
from src.data.data_persistence import data_persistence
from src.utils.logger import logger


class EnhancedDataManager(BaseDataManager):
    """增强的数据管理器，支持自动持久化"""
    
    def __init__(self, primary_source: str = 'tushare', use_cache: bool = True, enable_persistence: bool = True):
        """
        初始化增强数据管理器
        
        Args:
            primary_source: 主数据源
            use_cache: 是否使用缓存
            enable_persistence: 是否启用数据持久化
        """
        super().__init__(primary_source, use_cache)
        self.enable_persistence = enable_persistence
        self.persistence = data_persistence if enable_persistence else None
        logger.info(f"增强数据管理器初始化完成，持久化: {enable_persistence}")
    
    def get_stock_list(self, source: str = None, force_refresh: bool = False) -> Optional[pd.DataFrame]:
        """
        获取股票列表（增强版 - 支持数据库持久化）
        
        优先级：数据库 > 文件缓存 > API
        """
        # 1. 尝试从数据库读取（如果启用持久化且非强制刷新）
        if self.enable_persistence and not force_refresh:
            try:
                with self.persistence.db.mysql_session() as session:
                    from src.models.stock import StockBasic
                    results = session.query(StockBasic).filter(StockBasic.list_status == 'L').all()
                    if results:
                        data = [r.to_dict() for r in results]
                        df = pd.DataFrame(data)
                        logger.info(f"从数据库读取 {len(df)} 只股票")
                        return df
            except Exception as e:
                logger.debug(f"从数据库读取股票列表失败: {e}")
        
        # 2. 调用父类方法从API获取
        df = super().get_stock_list(source, force_refresh)
        
        # 3. 保存到数据库
        if df is not None and self.enable_persistence:
            try:
                self.persistence.save_stock_list(df)
            except Exception as e:
                logger.warning(f"保存股票列表到数据库失败: {e}")
        
        return df
    
    def get_stock_daily(self, ts_code: str, start_date: str = None, 
                       end_date: str = None, source: str = None,
                       adjust: str = 'qfq') -> Optional[pd.DataFrame]:
        """
        获取股票日线数据（增强版 - 支持数据库持久化）
        
        优先级：数据库 > API
        """
        # 1. 尝试从数据库读取
        if self.enable_persistence:
            db_df = self.persistence.get_daily_from_db(ts_code, start_date, end_date)
            if db_df is not None and not db_df.empty:
                # 检查数据是否完整（日期范围）
                if self._is_data_complete(db_df, start_date, end_date):
                    return db_df
                else:
                    logger.debug(f"数据库数据不完整，从API获取 [{ts_code}]")
        
        # 2. 从API获取
        df = super().get_stock_daily(ts_code, start_date, end_date, source, adjust)
        
        # 3. 保存到数据库
        if df is not None and self.enable_persistence:
            try:
                self.persistence.save_daily_data(df, ts_code)
            except Exception as e:
                logger.warning(f"保存日线数据到数据库失败 [{ts_code}]: {e}")
        
        return df
    
    def get_stock_realtime(self, ts_codes: Union[str, List[str]] = None, 
                          source: str = None) -> Optional[pd.DataFrame]:
        """
        获取实时行情（增强版 - 支持数据库持久化）
        
        优先级：数据库（5分钟内） > API
        """
        if isinstance(ts_codes, str):
            ts_codes = [ts_codes]
        
        # 1. 尝试从数据库读取（5分钟内的数据视为有效）
        if self.enable_persistence and ts_codes:
            db_df = self.persistence.get_realtime_from_db(ts_codes)
            if db_df is not None and not db_df.empty:
                # 检查数据新鲜度（5分钟内）
                if self._is_realtime_fresh(db_df, minutes=5):
                    return db_df
        
        # 2. 从API获取
        df = super().get_stock_realtime(ts_codes, source)
        
        # 3. 保存到数据库
        if df is not None and self.enable_persistence:
            try:
                self.persistence.save_realtime_data(df)
            except Exception as e:
                logger.warning(f"保存实时行情到数据库失败: {e}")
        
        return df
    
    def get_stock_intraday(self, ts_code: str, trade_date: str = None, period: str = '1', 
                          force_refresh: bool = False) -> Optional[pd.DataFrame]:
        """
        获取分钟级分时数据（异步更新策略）
        
        策略：
        1. 立即查询并返回数据库中的任何可用数据（当天或历史）
        2. 启动后台线程异步更新当天数据（不等待）
        3. 如果数据库完全无数据，返回None
        """
        if not trade_date:
            trade_date = datetime.now().strftime('%Y-%m-%d')
        
        # === 第一步：立即从数据库查找可用数据（同步、快速） ===
        result_df = None
        
        if self.enable_persistence:
            # 1.1 先查当天数据
            try:
                current_df = self.persistence.get_intraday_from_db(ts_code, trade_date)
                if current_df is not None and not current_df.empty:
                    logger.info(f"立即返回当天缓存 [{ts_code}] {trade_date}: {len(current_df)}条")
                    result_df = current_df
            except Exception as e:
                logger.debug(f"查询当天数据失败: {e}")
            
            # 1.2 如果当天没有，快速查找最近7天的历史数据
            if result_df is None:
                from datetime import timedelta
                current_date = datetime.strptime(trade_date, '%Y-%m-%d')
                
                for days_back in range(1, 8):
                    fallback_date = (current_date - timedelta(days=days_back)).strftime('%Y-%m-%d')
                    try:
                        fallback_df = self.persistence.get_intraday_from_db(ts_code, fallback_date)
                        if fallback_df is not None and not fallback_df.empty:
                            logger.info(f"立即返回历史数据 [{ts_code}] {fallback_date}: {len(fallback_df)}条")
                            # 标记为历史数据
                            fallback_df['is_historical'] = True
                            fallback_df['actual_date'] = fallback_date
                            result_df = fallback_df
                            break
                    except Exception as e:
                        logger.debug(f"查询 {fallback_date} 失败: {e}")
                        continue
        
        # === 第二步：启动后台异步更新任务（不等待结果） ===
        if not force_refresh:  # 如果是强制刷新，不启动后台任务
            self._schedule_background_refresh(ts_code, trade_date, period)
        
        # === 第三步：返回结果（可能是当天数据、历史数据或None） ===
        if result_df is None:
            logger.warning(f"数据库无可用数据 [{ts_code}]，请稍后刷新")
        
        return result_df
    
    def _schedule_background_refresh(self, ts_code: str, trade_date: str, period: str = '1'):
        """后台异步更新数据（简单版：直接调用，不阻塞主流程）"""
        try:
            import threading
            
            def refresh_task():
                try:
                    logger.info(f"后台更新任务启动 [{ts_code}]")
                    df = super(EnhancedDataManager, self).get_stock_intraday(ts_code, trade_date, period)
                    
                    if df is not None and not df.empty and self.enable_persistence:
                        self.persistence.save_intraday_data(df, ts_code, trade_date)
                        logger.info(f"后台更新成功 [{ts_code}]: {len(df)}条")
                except Exception as e:
                    logger.debug(f"后台更新失败 [{ts_code}]: {e}")
            
            # 启动后台线程
            thread = threading.Thread(target=refresh_task, daemon=True)
            thread.start()
            
        except Exception as e:
            logger.debug(f"启动后台任务失败: {e}")
    
    def _is_data_complete(self, df: pd.DataFrame, start_date: str, end_date: str) -> bool:
        """检查数据是否完整"""
        if df is None or df.empty:
            return False
        
        # 简单检查：如果有数据且数量合理，认为完整
        # 更复杂的检查可以比对日期范围
        return len(df) > 0
    
    def _is_realtime_fresh(self, df: pd.DataFrame, minutes: int = 5) -> bool:
        """检查实时数据是否新鲜（在指定分钟内）"""
        if df is None or df.empty:
            return False
        
        try:
            # 假设DataFrame有updated_at字段
            if 'updated_at' in df.columns:
                latest_update = pd.to_datetime(df['updated_at'].max())
                time_diff = (datetime.now() - latest_update).total_seconds() / 60
                return time_diff <= minutes
        except Exception:
            pass
        
        return False


# 创建全局增强实例
enhanced_data_manager = EnhancedDataManager(primary_source='tushare', use_cache=True, enable_persistence=True)

__all__ = ['EnhancedDataManager', 'enhanced_data_manager']
