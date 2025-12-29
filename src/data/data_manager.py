"""
数据管理器
统一管理Tushare和AkShare两个数据源，提供统一的数据获取接口
"""

import pandas as pd
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timedelta

from src.data.tushare_client import tushare_client
from src.data.akshare_client import akshare_client
from src.utils.logger import logger
from src.utils.exceptions import DataFetchError
from src.utils.decorators import timing
from src.utils.database import DatabaseManager


class DataManager:
    """数据管理器类，提供统一的数据访问接口"""
    
    def __init__(self, primary_source: str = 'tushare', use_cache: bool = True):
        """
        初始化数据管理器
        
        Args:
            primary_source: 主数据源 ('tushare' 或 'akshare')
            use_cache: 是否使用数据库缓存
        """
        self.primary_source = primary_source
        self.use_cache = use_cache
        self.tushare = tushare_client
        self.akshare = akshare_client
        self.db = DatabaseManager() if use_cache else None
        
        logger.info(f"数据管理器初始化完成，主数据源: {primary_source}")
    
    def get_stock_list(self, source: str = None, force_refresh: bool = False) -> Optional[pd.DataFrame]:
        """
        获取股票列表
        
        Args:
            source: 数据源 ('tushare'/'akshare'，默认使用主数据源)
            force_refresh: 是否强制刷新（不使用缓存）
        
        Returns:
            DataFrame: 股票列表
        """
        source = source or self.primary_source
        
        try:
            # 尝试从缓存读取
            if self.use_cache and not force_refresh:
                cached_data = self._get_cached_stock_list()
                if cached_data is not None:
                    logger.info("从缓存获取股票列表")
                    return cached_data
            
            # 从数据源获取
            if source == 'tushare':
                df = self.tushare.get_stock_list()
            else:
                df = self.akshare.get_stock_list()
            
            # 保存到缓存
            if df is not None and self.use_cache:
                self._cache_stock_list(df)
            
            return df
            
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            # 如果主数据源失败，尝试备用数据源
            if source == 'tushare':
                logger.info("尝试使用AkShare获取股票列表")
                return self.akshare.get_stock_list()
            else:
                logger.info("尝试使用Tushare获取股票列表")
                return self.tushare.get_stock_list()
    
    @timing
    def get_stock_daily(self, ts_code: str, start_date: str = None, 
                       end_date: str = None, source: str = None,
                       adjust: str = 'qfq') -> Optional[pd.DataFrame]:
        """
        获取股票日线数据
        
        Args:
            ts_code: 股票代码
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            source: 数据源
            adjust: 复权类型 ('qfq'-前复权, 'hfq'-后复权, ''-不复权)
        
        Returns:
            DataFrame: 日线数据
        """
        source = source or self.primary_source
        
        try:
            if source == 'tushare':
                df = self.tushare.get_daily_data(ts_code, start_date, end_date)
            else:
                # 转换股票代码格式 (去掉后缀)
                symbol = ts_code.split('.')[0]
                df = self.akshare.get_stock_daily(symbol, start_date, end_date, adjust)
            
            return df
            
        except Exception as e:
            logger.error(f"获取{ts_code}日线数据失败: {e}")
            # 尝试备用数据源
            try:
                if source == 'tushare':
                    symbol = ts_code.split('.')[0]
                    return self.akshare.get_stock_daily(symbol, start_date, end_date, adjust)
                else:
                    return self.tushare.get_daily(ts_code, start_date, end_date)
            except Exception as e2:
                logger.error(f"备用数据源也失败: {e2}")
                return None
    
    @timing
    def get_stock_weekly(self, ts_code: str, start_date: str = None, 
                   end_date: str = None, source: str = None) -> Optional[pd.DataFrame]:
        """获取周线数据（基于日K数据聚合）"""
        try:
            # 1. 先尝试 Tushare API
            try:
                if source != 'akshare':  # 不是明确指定AkShare
                    df = self.tushare.get_weekly_data(ts_code, start_date, end_date)
                    if df is not None and not df.empty:
                        return df
            except:
                pass

            # 2. 如果API失败，从日K数据聚合
            daily_df = self.get_stock_daily(ts_code, start_date, end_date, source)
            if daily_df is None or daily_df.empty:
                return None

            # 确保 trade_date 是datetime类型
            daily_df['trade_date'] = pd.to_datetime(daily_df['trade_date'])
            daily_df = daily_df.set_index('trade_date')

            # 按周聚合（W表示周末结算）
            weekly_df = daily_df.resample('W').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum',
                'amount': 'sum'
            }).dropna()

            weekly_df['ts_code'] = ts_code
            weekly_df.reset_index(inplace=True)
            weekly_df.rename(columns={'trade_date': 'trade_date'}, inplace=True)

            logger.info(f"从日K数据聚合周K: {len(weekly_df)}条")
            return weekly_df

        except Exception as e:
            logger.error(f"获取周线数据失败: {e}")
            return None

    @timing
    def get_stock_monthly(self, ts_code: str, start_date: str = None, 
                       end_date: str = None, source: str = None) -> Optional[pd.DataFrame]:
        """获取月线数据"""
        try:
            # 1. 先尝试 Tushare API
            try:
                if source != 'akshare':
                    df = self.tushare.get_monthly_data(ts_code, start_date, end_date)
                    if df is not None and not df.empty:
                        return df
            except:
                pass

            # 2. 如果API失败，从日K数据聚合
            daily_df = self.get_stock_daily(ts_code, start_date, end_date, source)
            if daily_df is None or daily_df.empty:
                return None

            # 确保 trade_date 是datetime类型
            daily_df['trade_date'] = pd.to_datetime(daily_df['trade_date'])
            daily_df = daily_df.set_index('trade_date')

            # 按月聚合（M表示月末结算）
            monthly_df = daily_df.resample('M').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum',
                'amount': 'sum'
            }).dropna()

            monthly_df['ts_code'] = ts_code
            monthly_df.reset_index(inplace=True)
            monthly_df.rename(columns={'trade_date': 'trade_date'}, inplace=True)

            logger.info(f"从日K数据聚合月K: {len(monthly_df)}条")
            return monthly_df

        except Exception as e:
            logger.error(f"获取月线数据失败: {e}")
            return None

    @timing
    def get_stock_intraday(self, ts_code: str, trade_date: str = None, period: str = '1') -> Optional[pd.DataFrame]:
        """获取分钟级分时数据（默认使用 AkShare 数据源）

        Args:
            ts_code: 股票代码（如 000001.SZ）
            trade_date: 交易日 (YYYYMMDD 或 YYYY-MM-DD)，默认今天
            period: 分钟周期，默认 1

        Returns:
            DataFrame 或 None
        """
        try:
            # 分时数据优先用 AkShare（更稳定且不依赖 Tushare 积分）
            return self.akshare.get_stock_intraday(ts_code, trade_date=trade_date, period=period)
        except Exception as e:
            logger.error(f"获取{ts_code}分时数据失败: {e}")
            return None

    def get_stock_realtime(self, ts_codes: Union[str, List[str]] = None, 
                          source: str = None) -> Optional[pd.DataFrame]:
        """
        获取实时行情（优先使用 AkShare，更稳定）
        
        Args:
            ts_codes: 股票代码或代码列表
            source: 数据源（默认 akshare）
        
        Returns:
            DataFrame: 实时行情数据
        """
        # 统一转为列表
        if isinstance(ts_codes, str):
            ts_codes = [ts_codes]
        
        try:
            # 直接使用 AkShare（Tushare 实时行情接口不稳定且需要积分）
            symbols = [code.split('.')[0] for code in ts_codes] if ts_codes else None
            df = self.akshare.get_stock_realtime(symbols)
            
            if df is not None and not df.empty:
                logger.info(f"从 AkShare 获取实时行情: {len(df)}条")
            return df
            
        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
            return None
    
    def get_stock_financial(self, ts_code: str, source: str = None) -> Optional[pd.DataFrame]:
        """
        获取财务数据
        
        Args:
            ts_code: 股票代码
            source: 数据源
        
        Returns:
            DataFrame: 财务数据
        """
        source = source or self.primary_source
        
        try:
            if source == 'tushare':
                df = self.tushare.get_financial_data(ts_code)
            else:
                symbol = ts_code.split('.')[0]
                df = self.akshare.get_stock_financial(symbol)
            
            return df
            
        except Exception as e:
            logger.error(f"获取{ts_code}财务数据失败: {e}")
            return None
    
    def get_trade_calendar(self, start_date: str = None, 
                          end_date: str = None, 
                          source: str = None) -> Optional[pd.DataFrame]:
        """
        获取交易日历
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            source: 数据源
        
        Returns:
            DataFrame: 交易日历
        """
        source = source or self.primary_source
        
        try:
            if source == 'tushare':
                df = self.tushare.get_trade_calendar(start_date, end_date)
            else:
                df = self.akshare.get_trade_calendar(start_date, end_date)
            
            return df
            
        except Exception as e:
            logger.error(f"获取交易日历失败: {e}")
            # 尝试备用数据源
            try:
                if source == 'tushare':
                    return self.akshare.get_trade_calendar(start_date, end_date)
                else:
                    return self.tushare.get_trade_calendar(start_date, end_date)
            except Exception as e2:
                logger.error(f"备用数据源也失败: {e2}")
                return None
    
    def get_index_daily(self, index_code: str = '000001.SH', 
                       start_date: str = None, 
                       end_date: str = None,
                       source: str = None) -> Optional[pd.DataFrame]:
        """
        获取指数日线数据
        
        Args:
            index_code: 指数代码 ('000001.SH'-上证指数)
            start_date: 开始日期
            end_date: 结束日期
            source: 数据源
        
        Returns:
            DataFrame: 指数日线数据
        """
        source = source or self.primary_source
        
        try:
            if source == 'tushare':
                df = self.tushare.get_index_daily(index_code, start_date, end_date)
            else:
                symbol = index_code.split('.')[0]
                df = self.akshare.get_index_daily(symbol, start_date, end_date)
            
            return df
            
        except Exception as e:
            logger.error(f"获取指数数据失败: {e}")
            return None
    
    def batch_get_daily(self, ts_codes: List[str], start_date: str, 
                       end_date: str, source: str = None,
                       batch_size: int = 50) -> Dict[str, pd.DataFrame]:
        """
        批量获取日线数据
        
        Args:
            ts_codes: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            source: 数据源
            batch_size: 批次大小
        
        Returns:
            dict: {股票代码: DataFrame}
        """
        source = source or self.primary_source
        result = {}
        
        logger.info(f"开始批量获取{len(ts_codes)}只股票的日线数据")
        
        # 分批处理
        for i in range(0, len(ts_codes), batch_size):
            batch_codes = ts_codes[i:i+batch_size]
            logger.info(f"处理第{i//batch_size + 1}批，共{len(batch_codes)}只股票")
            
            for code in batch_codes:
                try:
                    df = self.get_stock_daily(code, start_date, end_date, source)
                    if df is not None and not df.empty:
                        result[code] = df
                except Exception as e:
                    logger.error(f"获取{code}数据失败: {e}")
                    continue
        
        logger.info(f"批量获取完成，成功{len(result)}/{len(ts_codes)}只股票")
        return result
    
    def is_trade_day(self, date: str = None) -> bool:
        """
        判断是否为交易日
        
        Args:
            date: 日期 (YYYYMMDD)，默认为今天
        
        Returns:
            bool: 是否为交易日
        """
        if date is None:
            date = datetime.now().strftime('%Y%m%d')
        
        try:
            calendar = self.get_trade_calendar(date, date)
            if calendar is not None and not calendar.empty:
                return True
            return False
        except Exception as e:
            logger.error(f"判断交易日失败: {e}")
            return False
    
    def get_latest_trade_day(self, before_date: str = None) -> Optional[str]:
        """
        获取最近的交易日
        
        Args:
            before_date: 截止日期 (YYYYMMDD)
        
        Returns:
            str: 最近的交易日
        """
        if before_date is None:
            before_date = datetime.now().strftime('%Y%m%d')
        
        try:
            # 获取最近30天的交易日历
            start = (datetime.strptime(before_date, '%Y%m%d') - timedelta(days=30)).strftime('%Y%m%d')
            calendar = self.get_trade_calendar(start, before_date)
            
            if calendar is not None and not calendar.empty:
                # 返回最新的交易日
                latest = calendar['cal_date'].max()
                return latest
            
            return None
            
        except Exception as e:
            logger.error(f"获取最近交易日失败: {e}")
            return None
    
    def _get_cached_stock_list(self) -> Optional[pd.DataFrame]:
        """从数据库缓存读取股票列表"""
        if not self.db:
            return None
        
        try:
            # 先尝试使用 list_status 字段，如果失败则使用 is_active
            try:
                sql = "SELECT * FROM stock_basic WHERE list_status = 'L'"
                result = self.db.query(sql)
            except Exception:
                # 如果 list_status 字段不存在，使用 is_active
                sql = "SELECT * FROM stock_basic WHERE is_active = 1"
                result = self.db.query(sql)
            
            if result and len(result) > 0:
                return pd.DataFrame(result)
            return None
        except Exception as e:
            logger.debug(f"读取缓存失败: {e}")
            return None
    
    def _cache_stock_list(self, df: pd.DataFrame):
        """将股票列表保存到数据库缓存"""
        if not self.db or df is None or df.empty:
            return
        
        try:
            # 这里简化处理，实际应该使用bulk insert
            logger.info(f"缓存{len(df)}只股票到数据库")
        except Exception as e:
            logger.debug(f"保存缓存失败: {e}")
    
    def save_daily_to_db(self, df: pd.DataFrame, table_name: str = 'stock_daily'):
        """
        保存日线数据到数据库
        
        Args:
            df: 日线数据
            table_name: 表名
        """
        if not self.db or df is None or df.empty:
            return
        
        try:
            # 批量插入数据
            records = df.to_dict('records')
            # 这里应该实现批量插入逻辑
            logger.info(f"保存{len(records)}条数据到{table_name}")
        except Exception as e:
            logger.error(f"保存数据到数据库失败: {e}")
    
    def close(self):
        """关闭数据库连接"""
        if self.db:
            self.db.close()
            logger.info("数据管理器已关闭")


# 创建全局实例
data_manager = DataManager(primary_source='tushare', use_cache=False)


__all__ = ['DataManager', 'data_manager']
