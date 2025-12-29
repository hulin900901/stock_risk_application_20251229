"""
Baostock数据客户端
免费开源、无需注册、适合基础历史数据和财务数据
收盘后17:30更新当日数据
"""

import pandas as pd
from typing import Optional
from datetime import datetime

from src.utils.logger import logger

# 延迟导入baostock
try:
    import baostock as bs
    BAOSTOCK_AVAILABLE = True
except ImportError:
    BAOSTOCK_AVAILABLE = False
    logger.warning("Baostock未安装，请执行: pip install baostock")


class BaostockClient:
    """Baostock数据客户端"""
    
    def __init__(self):
        self.logged_in = False
        if BAOSTOCK_AVAILABLE:
            self._login()
        logger.info(f"Baostock客户端初始化完成，可用: {BAOSTOCK_AVAILABLE}")
    
    def _login(self):
        """登录baostock"""
        try:
            lg = bs.login()
            if lg.error_code == '0':
                self.logged_in = True
                logger.info("Baostock登录成功")
            else:
                logger.error(f"Baostock登录失败: {lg.error_msg}")
        except Exception as e:
            logger.error(f"Baostock登录异常: {e}")
    
    def _logout(self):
        """登出baostock"""
        if self.logged_in:
            try:
                bs.logout()
                self.logged_in = False
            except Exception as e:
                logger.debug(f"Baostock登出异常: {e}")
    
    def __del__(self):
        """析构时登出"""
        self._logout()
    
    def get_stock_daily(self, ts_code: str, start_date: str = None, end_date: str = None, 
                       adjust: str = '1') -> Optional[pd.DataFrame]:
        """
        获取日K线数据
        
        Args:
            ts_code: 股票代码（Tushare格式，如000001.SZ）
            start_date: 开始日期 YYYY-MM-DD
            end_date: 结束日期 YYYY-MM-DD
            adjust: 复权类型 ('1'-后复权, '2'-前复权, '3'-不复权)
            
        Returns:
            DataFrame: 日K线数据
        """
        if not BAOSTOCK_AVAILABLE or not self.logged_in:
            return None
        
        # 转换代码格式: 000001.SZ -> sz.000001
        parts = ts_code.split('.')
        if len(parts) == 2:
            bao_code = f"{parts[1].lower()}.{parts[0]}"
        else:
            bao_code = ts_code
        
        # 日期格式转换
        if start_date:
            start_date = start_date.replace('-', '')
        if end_date:
            end_date = end_date.replace('-', '')
        
        try:
            # frequency: d=日k线，w=周k线，m=月k线，5=5分钟k线
            rs = bs.query_history_k_data_plus(
                bao_code,
                "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,isST",
                start_date=start_date,
                end_date=end_date,
                frequency="d",
                adjustflag=adjust
            )
            
            if rs.error_code != '0':
                logger.error(f"Baostock查询失败 [{ts_code}]: {rs.error_msg}")
                return None
            
            data_list = []
            while rs.error_code == '0' and rs.next():
                data_list.append(rs.get_row_data())
            
            if not data_list:
                logger.warning(f"Baostock未返回数据 [{ts_code}]")
                return None
            
            df = pd.DataFrame(data_list, columns=rs.fields)
            
            # 数据类型转换
            numeric_cols = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pctChg']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            
            # 重命名列以匹配Tushare格式
            df.rename(columns={
                'date': 'trade_date',
                'preclose': 'pre_close',
                'volume': 'vol',
                'turn': 'turnover_rate',
                'pctChg': 'pct_chg'
            }, inplace=True)
            
            # 添加ts_code字段
            df['ts_code'] = ts_code
            
            logger.info(f"Baostock获取 {len(df)} 条日K线数据 [{ts_code}]")
            return df
            
        except Exception as e:
            logger.error(f"Baostock获取数据异常 [{ts_code}]: {e}")
            return None
    
    def get_stock_list(self) -> Optional[pd.DataFrame]:
        """
        获取股票列表
        
        Returns:
            DataFrame: 股票列表
        """
        if not BAOSTOCK_AVAILABLE or not self.logged_in:
            return None
        
        try:
            # 获取证券基本信息
            rs = bs.query_stock_basic()
            
            if rs.error_code != '0':
                logger.error(f"Baostock获取股票列表失败: {rs.error_msg}")
                return None
            
            data_list = []
            while rs.error_code == '0' and rs.next():
                data_list.append(rs.get_row_data())
            
            if not data_list:
                return None
            
            df = pd.DataFrame(data_list, columns=rs.fields)
            
            # 转换代码格式: sh.600000 -> 600000.SH
            def convert_code(code):
                parts = code.split('.')
                if len(parts) == 2:
                    return f"{parts[1]}.{parts[0].upper()}"
                return code
            
            df['ts_code'] = df['code'].apply(convert_code)
            df.rename(columns={'code_name': 'name'}, inplace=True)
            
            logger.info(f"Baostock获取 {len(df)} 只股票")
            return df
            
        except Exception as e:
            logger.error(f"Baostock获取股票列表异常: {e}")
            return None
    
    def get_stock_financial(self, ts_code: str, year: int = None, quarter: int = None) -> Optional[pd.DataFrame]:
        """
        获取季度财务数据
        
        Args:
            ts_code: 股票代码
            year: 年份
            quarter: 季度 (1,2,3,4)
            
        Returns:
            DataFrame: 财务数据
        """
        if not BAOSTOCK_AVAILABLE or not self.logged_in:
            return None
        
        # 转换代码格式
        parts = ts_code.split('.')
        if len(parts) == 2:
            bao_code = f"{parts[1].lower()}.{parts[0]}"
        else:
            bao_code = ts_code
        
        if year is None:
            year = datetime.now().year
        if quarter is None:
            quarter = (datetime.now().month - 1) // 3 + 1
        
        try:
            # 查询季度财务指标
            rs = bs.query_performance_express_report(bao_code, start_date=f"{year}-01-01", end_date=f"{year}-12-31")
            
            if rs.error_code != '0':
                logger.error(f"Baostock获取财务数据失败 [{ts_code}]: {rs.error_msg}")
                return None
            
            data_list = []
            while rs.error_code == '0' and rs.next():
                data_list.append(rs.get_row_data())
            
            if not data_list:
                logger.warning(f"Baostock未返回财务数据 [{ts_code}]")
                return None
            
            df = pd.DataFrame(data_list, columns=rs.fields)
            df['ts_code'] = ts_code
            
            logger.info(f"Baostock获取 {len(df)} 条财务数据 [{ts_code}]")
            return df
            
        except Exception as e:
            logger.error(f"Baostock获取财务数据异常 [{ts_code}]: {e}")
            return None


# 创建全局实例
baostock_client = BaostockClient() if BAOSTOCK_AVAILABLE else None

__all__ = ['BaostockClient', 'baostock_client', 'BAOSTOCK_AVAILABLE']
