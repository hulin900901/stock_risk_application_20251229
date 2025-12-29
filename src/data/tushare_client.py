"""
Tushare数据客户端
从Tushare Pro获取股票数据
"""

import time
from pathlib import Path

import tushare as ts
import pandas as pd
from typing import Optional, List, Union
from datetime import datetime, timedelta

from config_loader import get_config
from src.utils.logger import get_logger
from src.utils.decorators import retry, cache_result
from src.utils.exceptions import DataSourceError
from src.utils.helpers import normalize_stock_code

logger = get_logger(__name__)


class TushareClient:
    """Tushare数据客户端"""
    
    def __init__(self):
        """初始化Tushare客户端"""
        self.config = get_config()
        tushare_config = self.config.get_data_source_config('tushare')
        
        token = tushare_config.get('token')
        if not token or 'YOUR_' in token.upper():
            raise DataSourceError("Tushare Token未配置，请在.env文件中设置TUSHARE_TOKEN")
        
        # 设置token
        ts.set_token(token)
        self.pro = ts.pro_api()
        
        self.timeout = tushare_config.get('timeout', 30)
        logger.info("Tushare客户端初始化成功")
    
    def _stock_list_cache_path(self, exchange: str, list_status: str) -> Optional[Path]:
        """本地缓存路径（用于缓解Tushare频控）。"""
        try:
            cache_dir = Path('cache')
            cache_dir.mkdir(parents=True, exist_ok=True)
            ex = exchange or 'all'
            ls = list_status or 'all'
            return cache_dir / f"tushare_stock_basic_{ex}_{ls}.csv"
        except Exception:
            return None

    @retry(max_attempts=3, delay=1.0)
    def get_stock_list(self, exchange: str = '', list_status: str = 'L', force_refresh: bool = False) -> pd.DataFrame:
        """
        获取股票列表
        
        Args:
            exchange: 交易所代码 (SSE上交所, SZSE深交所)
            list_status: 上市状态 (L上市, D退市, P暂停上市)
            
        Returns:
            股票列表DataFrame
        """
        cache_path = self._stock_list_cache_path(exchange, list_status)
        cache_ttl_seconds = 24 * 3600

        # 先尝试读取缓存（避免频控）
        if not force_refresh and cache_path and cache_path.exists():
            try:
                age = time.time() - cache_path.stat().st_mtime
                if age < cache_ttl_seconds:
                    df_cached = pd.read_csv(cache_path)
                    if not df_cached.empty:
                        logger.info(f"使用本地缓存股票列表: {cache_path} (age={int(age)}s)")
                        return df_cached
            except Exception:
                pass

        try:
            logger.info(f"获取股票列表: exchange={exchange}, list_status={list_status}")

            df = self.pro.stock_basic(
                exchange=exchange,
                list_status=list_status,
                fields='ts_code,symbol,name,area,industry,market,list_date'
            )

            if cache_path:
                try:
                    df.to_csv(cache_path, index=False, encoding='utf-8')
                except Exception:
                    pass

            logger.info(f"成功获取{len(df)}只股票")
            return df

        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")

            # 频控/网络异常时，退回到缓存（哪怕过期）
            if cache_path and cache_path.exists():
                try:
                    df_cached = pd.read_csv(cache_path)
                    if not df_cached.empty:
                        logger.warning("Tushare获取失败，使用本地缓存股票列表")
                        return df_cached
                except Exception:
                    pass

            raise DataSourceError(f"获取股票列表失败: {e}")
    
    @retry(max_attempts=3, delay=1.0)
    def get_daily_data(self, 
                       ts_code: str,
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> pd.DataFrame:
        """
        获取日线行情数据
        
        Args:
            ts_code: 股票代码 (如 000001.SZ)
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            
        Returns:
            日线数据DataFrame
        """
        try:
            # 标准化股票代码
            ts_code = normalize_stock_code(ts_code)
            
            # 默认获取最近1年的数据
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365)).strftime('%Y%m%d')
            
            logger.info(f"获取日线数据: {ts_code}, {start_date} - {end_date}")
            
            df = self.pro.daily(
                ts_code=ts_code,
                start_date=start_date,
                end_date=end_date
            )
            
            if df.empty:
                logger.warning(f"{ts_code} 没有数据")
                return pd.DataFrame()
            
            # 按日期排序
            df = df.sort_values('trade_date')
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            
            logger.info(f"成功获取{ts_code}的{len(df)}条数据")
            return df
            
        except Exception as e:
            logger.error(f"获取日线数据失败: {e}")
            raise DataSourceError(f"获取日线数据失败: {e}")
    
    @retry(max_attempts=3, delay=1.0)
    def get_weekly_data(self, 
                       ts_code: str,
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> pd.DataFrame:
        """获取周线数据"""
        try:
            ts_code = normalize_stock_code(ts_code)
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365*2)).strftime('%Y%m%d') # 2 years default for weekly
            
            logger.info(f"获取周线数据: {ts_code}, {start_date} - {end_date}")
            df = self.pro.weekly(ts_code=ts_code, start_date=start_date, end_date=end_date)
            
            if df.empty:
                return pd.DataFrame()
                
            df = df.sort_values('trade_date')
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            return df
        except Exception as e:
            logger.error(f"获取周线数据失败: {e}")
            raise DataSourceError(f"获取周线数据失败: {e}")

    @retry(max_attempts=3, delay=1.0)
    def get_monthly_data(self, 
                       ts_code: str,
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> pd.DataFrame:
        """获取月线数据"""
        try:
            ts_code = normalize_stock_code(ts_code)
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365*5)).strftime('%Y%m%d') # 5 years default for monthly
            
            logger.info(f"获取月线数据: {ts_code}, {start_date} - {end_date}")
            df = self.pro.monthly(ts_code=ts_code, start_date=start_date, end_date=end_date)
            
            if df.empty:
                return pd.DataFrame()
                
            df = df.sort_values('trade_date')
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            return df
        except Exception as e:
            logger.error(f"获取月线数据失败: {e}")
            raise DataSourceError(f"获取月线数据失败: {e}")

    @retry(max_attempts=3, delay=1.0)
    def get_realtime_quote(self, ts_codes: Optional[Union[str, List[str]]] = None) -> pd.DataFrame:
        """
        获取实时行情(需要较高积分)
        
        Args:
            ts_codes: 股票代码列表
            
        Returns:
            实时行情DataFrame
        """
        try:
            if not ts_codes:
                return pd.DataFrame()

            if isinstance(ts_codes, str):
                ts_codes = [c.strip() for c in ts_codes.split(',') if c.strip()]

            # 标准化股票代码
            ts_codes = [normalize_stock_code(code) for code in ts_codes]
            ts_codes_str = ','.join(ts_codes)

            logger.info(f"获取实时行情: {len(ts_codes)}只股票")

            # 注意：此接口需要较高积分
            df = self.pro.realtime_quote(ts_code=ts_codes_str)

            logger.info("成功获取实时行情")
            return df

        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
            # 实时行情失败不抛出异常，返回空DataFrame
            return pd.DataFrame()
    
    @retry(max_attempts=3, delay=1.0)
    def get_financial_data(self,
                          ts_code: str,
                          start_date: Optional[str] = None,
                          end_date: Optional[str] = None) -> pd.DataFrame:
        """
        获取财务指标数据
        
        Args:
            ts_code: 股票代码
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            
        Returns:
            财务指标DataFrame
        """
        try:
            ts_code = normalize_stock_code(ts_code)
            
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365*3)).strftime('%Y%m%d')
            
            logger.info(f"获取财务数据: {ts_code}")
            
            df = self.pro.fina_indicator(
                ts_code=ts_code,
                start_date=start_date,
                end_date=end_date
            )
            
            if df.empty:
                logger.warning(f"{ts_code} 没有财务数据")
                return pd.DataFrame()
            
            logger.info(f"成功获取{ts_code}的{len(df)}条财务数据")
            return df
            
        except Exception as e:
            logger.error(f"获取财务数据失败: {e}")
            raise DataSourceError(f"获取财务数据失败: {e}")
    
    @retry(max_attempts=3, delay=1.0)
    @cache_result(ttl=3600)  # 缓存1小时
    def get_trade_calendar(self,
                           start_date: Optional[str] = None,
                           end_date: Optional[str] = None) -> pd.DataFrame:
        """
        获取交易日历
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            
        Returns:
            交易日历DataFrame
        """
        try:
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365)).strftime('%Y%m%d')
            
            logger.info(f"获取交易日历: {start_date} - {end_date}")
            
            df = self.pro.trade_cal(
                exchange='SSE',
                start_date=start_date,
                end_date=end_date
            )
            
            logger.info(f"成功获取交易日历")
            return df
            
        except Exception as e:
            logger.error(f"获取交易日历失败: {e}")
            raise DataSourceError(f"获取交易日历失败: {e}")
    
    @retry(max_attempts=3, delay=1.0)
    def get_index_daily(self,
                        ts_code: str = '000001.SH',
                        start_date: Optional[str] = None,
                        end_date: Optional[str] = None) -> pd.DataFrame:
        """获取指数日线数据"""
        try:
            if not end_date:
                end_date = datetime.now().strftime('%Y%m%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365)).strftime('%Y%m%d')

            ts_code = normalize_stock_code(ts_code)
            logger.info(f"获取指数日线数据: {ts_code}, {start_date} - {end_date}")

            df = self.pro.index_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            if df.empty:
                return pd.DataFrame()

            df = df.sort_values('trade_date')
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            return df
        except Exception as e:
            logger.error(f"获取指数日线数据失败: {e}")
            raise DataSourceError(f"获取指数日线数据失败: {e}")

    def is_trading_day(self, date: str) -> bool:
        """
        判断是否为交易日
        
        Args:
            date: 日期 (YYYYMMDD)
            
        Returns:
            是否为交易日
        """
        try:
            calendar = self.get_trade_calendar(start_date=date, end_date=date)
            if not calendar.empty:
                return int(calendar.iloc[0]['is_open']) == 1
            return False
        except Exception:
            return False


# 全局实例
_tushare_client: Optional[TushareClient] = None


def get_tushare_client() -> TushareClient:
    """获取全局Tushare客户端实例"""
    global _tushare_client
    if _tushare_client is None:
        _tushare_client = TushareClient()
    return _tushare_client


tushare_client = get_tushare_client()

if __name__ == "__main__":
    # 测试Tushare客户端
    try:
        client = get_tushare_client()
        
        # 测试获取股票列表
        print("\n测试获取股票列表...")
        stocks = client.get_stock_list()
        print(f"获取到{len(stocks)}只股票")
        print(stocks.head())
        
        # 测试获取日线数据
        print("\n测试获取日线数据...")
        daily_data = client.get_daily_data('000001.SZ')
        print(f"获取到{len(daily_data)}条数据")
        print(daily_data.head())
        
        # 测试交易日历
        print("\n测试交易日历...")
        today = datetime.now().strftime('%Y%m%d')
        is_trading = client.is_trading_day(today)
        print(f"今天{'是' if is_trading else '不是'}交易日")
        
    except Exception as e:
        print(f"测试失败: {e}")
