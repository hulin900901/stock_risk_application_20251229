"""
新浪财经数据客户端
免费、无需注册、实时性好（延迟约3秒）
适合获取实时行情数据
"""

import requests
import pandas as pd
from typing import Optional, List, Union
from datetime import datetime

from src.utils.logger import logger


class SinaFinanceClient:
    """新浪财经数据客户端"""
    
    BASE_URL = "https://hq.sinajs.cn/list="
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://finance.sina.com.cn/'
        })
        logger.info("新浪财经客户端初始化完成")
    
    def _convert_ts_code(self, ts_code: str) -> str:
        """
        转换股票代码格式
        000001.SZ -> sz000001
        600000.SH -> sh600000
        """
        code, market = ts_code.split('.')
        prefix = market.lower()  # SH -> sh, SZ -> sz
        return f"{prefix}{code}"
    
    def get_realtime_quote(self, ts_codes: Union[str, List[str]]) -> Optional[pd.DataFrame]:
        """
        获取实时行情
        
        Args:
            ts_codes: 股票代码或代码列表（支持 Tushare 格式）
            
        Returns:
            DataFrame: 实时行情数据
        """
        # 统一转为列表
        if isinstance(ts_codes, str):
            ts_codes = [ts_codes]
        
        # 限制每次最多100只股票
        if len(ts_codes) > 100:
            logger.warning(f"新浪财经建议每次查询≤100只股票，当前{len(ts_codes)}只，将分批查询")
            # 分批处理
            results = []
            for i in range(0, len(ts_codes), 100):
                batch = ts_codes[i:i+100]
                batch_df = self.get_realtime_quote(batch)
                if batch_df is not None:
                    results.append(batch_df)
            
            if results:
                return pd.concat(results, ignore_index=True)
            return None
        
        # 转换代码格式
        sina_codes = [self._convert_ts_code(code) for code in ts_codes]
        
        # 构建请求URL
        url = self.BASE_URL + ','.join(sina_codes)
        
        try:
            response = self.session.get(url, timeout=10)
            response.encoding = 'gbk'  # 新浪财经使用GBK编码
            
            if response.status_code != 200:
                logger.error(f"新浪财经请求失败: {response.status_code}")
                return None
            
            # 解析数据
            data_list = []
            lines = response.text.strip().split('\n')
            
            for i, line in enumerate(lines):
                if not line or '=""' in line:
                    continue
                
                try:
                    # 解析格式: var hq_str_sh600000="xxx,xxx,xxx";
                    parts = line.split('=')
                    if len(parts) < 2:
                        continue
                    
                    code_part = parts[0].replace('var hq_str_', '').strip()
                    data_part = parts[1].strip('";').strip('"')
                    
                    if not data_part:
                        logger.debug(f"股票 {ts_codes[i]} 无数据")
                        continue
                    
                    # 数据格式: 名称,今开,昨收,最新价,最高,最低,买价,卖价,成交量(股),成交额(元),...
                    fields = data_part.split(',')
                    
                    if len(fields) < 32:
                        logger.debug(f"数据字段不完整: {ts_codes[i]}")
                        continue
                    
                    data_list.append({
                        'ts_code': ts_codes[i],
                        'name': fields[0],
                        'open': float(fields[1]) if fields[1] else 0,
                        'pre_close': float(fields[2]) if fields[2] else 0,
                        'price': float(fields[3]) if fields[3] else 0,  # 当前价
                        'high': float(fields[4]) if fields[4] else 0,
                        'low': float(fields[5]) if fields[5] else 0,
                        'volume': int(fields[8]) if fields[8] else 0,  # 成交量(股)
                        'amount': float(fields[9]) if fields[9] else 0,  # 成交额(元)
                        'date': fields[30] if len(fields) > 30 else '',  # 日期
                        'time': fields[31] if len(fields) > 31 else '',  # 时间
                    })
                    
                except Exception as e:
                    logger.debug(f"解析股票 {ts_codes[i] if i < len(ts_codes) else 'unknown'} 失败: {e}")
                    continue
            
            if not data_list:
                logger.warning("新浪财经未返回有效数据")
                return None
            
            df = pd.DataFrame(data_list)
            
            # 计算涨跌幅和涨跌额
            df['change'] = df['price'] - df['pre_close']
            df['pct_change'] = (df['change'] / df['pre_close'] * 100).round(4)
            
            # 计算振幅
            df['amplitude'] = ((df['high'] - df['low']) / df['pre_close'] * 100).round(4)
            
            logger.info(f"新浪财经获取 {len(df)} 只股票实时行情")
            return df
            
        except Exception as e:
            logger.error(f"新浪财经获取数据失败: {e}")
            return None
    
    def get_stock_realtime(self, symbols: Union[str, List[str]] = None) -> Optional[pd.DataFrame]:
        """
        兼容接口：获取股票实时行情
        
        Args:
            symbols: 股票代码列表（Tushare格式）
            
        Returns:
            DataFrame: 实时行情数据
        """
        if symbols is None:
            logger.warning("新浪财经需要指定股票代码")
            return None
        
        return self.get_realtime_quote(symbols)
    
    def batch_get_quotes(self, ts_codes: List[str], batch_size: int = 100) -> Optional[pd.DataFrame]:
        """
        批量获取行情（自动分批）
        
        Args:
            ts_codes: 股票代码列表
            batch_size: 每批数量，默认100
            
        Returns:
            DataFrame: 合并后的行情数据
        """
        if not ts_codes:
            return None
        
        results = []
        total_batches = (len(ts_codes) + batch_size - 1) // batch_size
        
        for i in range(0, len(ts_codes), batch_size):
            batch = ts_codes[i:i+batch_size]
            batch_num = i // batch_size + 1
            
            logger.info(f"新浪财经批量查询 [{batch_num}/{total_batches}]: {len(batch)}只股票")
            
            df = self.get_realtime_quote(batch)
            if df is not None:
                results.append(df)
        
        if results:
            return pd.concat(results, ignore_index=True)
        
        return None


# 创建全局实例
sina_client = SinaFinanceClient()

__all__ = ['SinaFinanceClient', 'sina_client']
