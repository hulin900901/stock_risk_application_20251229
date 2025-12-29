"""
数据清洗模块 - 清洗和预处理股票数据
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import pandas as pd
import numpy as np
from typing import List, Optional, Dict, Tuple
from datetime import datetime, timedelta
from src.utils.logger import get_logger

logger = get_logger(__name__)


class DataCleaner:
    """
    数据清洗类
    
    提供各种数据清洗和预处理功能
    """
    
    @staticmethod
    def remove_duplicates(df: pd.DataFrame, 
                         subset: Optional[List[str]] = None,
                         keep: str = 'first') -> pd.DataFrame:
        """
        删除重复数据
        
        Args:
            df: 原始数据
            subset: 用于识别重复的列
            keep: 保留策略 ('first', 'last', False)
            
        Returns:
            清洗后的数据
        """
        before_count = len(df)
        df_cleaned = df.drop_duplicates(subset=subset, keep=keep)
        after_count = len(df_cleaned)
        
        if before_count > after_count:
            logger.info(f"删除 {before_count - after_count} 条重复数据")
        
        return df_cleaned
    
    @staticmethod
    def handle_missing_values(df: pd.DataFrame, 
                             method: str = 'drop',
                             fill_value: Optional[float] = None,
                             columns: Optional[List[str]] = None) -> pd.DataFrame:
        """
        处理缺失值
        
        Args:
            df: 原始数据
            method: 处理方法 ('drop', 'fill', 'ffill', 'bfill', 'interpolate')
            fill_value: 填充值 (当method='fill'时使用)
            columns: 要处理的列，None表示所有列
            
        Returns:
            处理后的数据
        """
        if columns is None:
            columns = df.columns.tolist()
        
        missing_count = df[columns].isnull().sum().sum()
        
        if missing_count == 0:
            return df
        
        logger.info(f"发现 {missing_count} 个缺失值，使用方法: {method}")
        
        df_cleaned = df.copy()
        
        if method == 'drop':
            # 删除包含缺失值的行
            df_cleaned = df_cleaned.dropna(subset=columns)
        
        elif method == 'fill':
            # 用指定值填充
            if fill_value is None:
                fill_value = 0
            df_cleaned[columns] = df_cleaned[columns].fillna(fill_value)
        
        elif method == 'ffill':
            # 前向填充
            df_cleaned[columns] = df_cleaned[columns].fillna(method='ffill')
        
        elif method == 'bfill':
            # 后向填充
            df_cleaned[columns] = df_cleaned[columns].fillna(method='bfill')
        
        elif method == 'interpolate':
            # 插值
            df_cleaned[columns] = df_cleaned[columns].interpolate()
        
        return df_cleaned
    
    @staticmethod
    def remove_outliers(df: pd.DataFrame, 
                       columns: List[str],
                       method: str = 'iqr',
                       threshold: float = 3.0) -> pd.DataFrame:
        """
        删除异常值
        
        Args:
            df: 原始数据
            columns: 要检查的列
            method: 检测方法 ('iqr', 'zscore')
            threshold: 阈值
            
        Returns:
            清洗后的数据
        """
        df_cleaned = df.copy()
        
        for col in columns:
            if col not in df.columns:
                continue
            
            if method == 'iqr':
                # IQR方法
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - threshold * IQR
                upper_bound = Q3 + threshold * IQR
                
                mask = (df[col] >= lower_bound) & (df[col] <= upper_bound)
                
            elif method == 'zscore':
                # Z-score方法
                mean = df[col].mean()
                std = df[col].std()
                z_scores = np.abs((df[col] - mean) / std)
                mask = z_scores < threshold
            
            else:
                logger.warning(f"未知的异常值检测方法: {method}")
                continue
            
            removed_count = (~mask).sum()
            if removed_count > 0:
                logger.info(f"列 {col} 删除 {removed_count} 个异常值")
                df_cleaned = df_cleaned[mask]
        
        return df_cleaned
    
    @staticmethod
    def clip_outliers(df: pd.DataFrame, 
                     columns: List[str],
                     lower_percentile: float = 0.01,
                     upper_percentile: float = 0.99) -> pd.DataFrame:
        """
        截断异常值（不删除，而是限制到边界值）
        
        Args:
            df: 原始数据
            columns: 要处理的列
            lower_percentile: 下界百分位数
            upper_percentile: 上界百分位数
            
        Returns:
            处理后的数据
        """
        df_cleaned = df.copy()
        
        for col in columns:
            if col not in df.columns:
                continue
            
            lower_bound = df[col].quantile(lower_percentile)
            upper_bound = df[col].quantile(upper_percentile)
            
            df_cleaned[col] = df[col].clip(lower_bound, upper_bound)
            
            clipped_count = ((df[col] < lower_bound) | (df[col] > upper_bound)).sum()
            if clipped_count > 0:
                logger.info(f"列 {col} 截断 {clipped_count} 个异常值")
        
        return df_cleaned
    
    @staticmethod
    def normalize_columns(df: pd.DataFrame, 
                         columns: List[str],
                         method: str = 'minmax') -> Tuple[pd.DataFrame, Dict]:
        """
        归一化列数据
        
        Args:
            df: 原始数据
            columns: 要归一化的列
            method: 归一化方法 ('minmax', 'zscore')
            
        Returns:
            (归一化后的数据, 归一化参数字典)
        """
        df_normalized = df.copy()
        params = {}
        
        for col in columns:
            if col not in df.columns:
                continue
            
            if method == 'minmax':
                # Min-Max归一化 [0, 1]
                min_val = df[col].min()
                max_val = df[col].max()
                
                if max_val > min_val:
                    df_normalized[col] = (df[col] - min_val) / (max_val - min_val)
                    params[col] = {'method': 'minmax', 'min': min_val, 'max': max_val}
            
            elif method == 'zscore':
                # Z-score标准化
                mean = df[col].mean()
                std = df[col].std()
                
                if std > 0:
                    df_normalized[col] = (df[col] - mean) / std
                    params[col] = {'method': 'zscore', 'mean': mean, 'std': std}
        
        logger.info(f"归一化 {len(columns)} 列，方法: {method}")
        return df_normalized, params
    
    @staticmethod
    def denormalize_columns(df: pd.DataFrame, 
                           params: Dict) -> pd.DataFrame:
        """
        反归一化列数据
        
        Args:
            df: 归一化后的数据
            params: 归一化参数字典
            
        Returns:
            反归一化后的数据
        """
        df_denormalized = df.copy()
        
        for col, param in params.items():
            if col not in df.columns:
                continue
            
            if param['method'] == 'minmax':
                min_val = param['min']
                max_val = param['max']
                df_denormalized[col] = df[col] * (max_val - min_val) + min_val
            
            elif param['method'] == 'zscore':
                mean = param['mean']
                std = param['std']
                df_denormalized[col] = df[col] * std + mean
        
        return df_denormalized
    
    @staticmethod
    def fix_price_data(df: pd.DataFrame) -> pd.DataFrame:
        """
        修复价格数据（确保 high >= low, close在high和low之间）
        
        Args:
            df: 包含OHLC数据的DataFrame
            
        Returns:
            修复后的数据
        """
        df_fixed = df.copy()
        
        if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            # 确保high是最高价
            df_fixed['high'] = df[['open', 'high', 'low', 'close']].max(axis=1)
            
            # 确保low是最低价
            df_fixed['low'] = df[['open', 'high', 'low', 'close']].min(axis=1)
            
            # 统计修复数量
            high_fixed = (df['high'] != df_fixed['high']).sum()
            low_fixed = (df['low'] != df_fixed['low']).sum()
            
            if high_fixed > 0 or low_fixed > 0:
                logger.info(f"修复价格数据: high修复{high_fixed}条, low修复{low_fixed}条")
        
        return df_fixed
    
    @staticmethod
    def fill_missing_dates(df: pd.DataFrame, 
                          date_column: str = 'trade_date',
                          freq: str = 'D') -> pd.DataFrame:
        """
        填充缺失的日期（补充交易日）
        
        Args:
            df: 原始数据
            date_column: 日期列名
            freq: 频率 ('D'=日, 'W'=周, 'M'=月)
            
        Returns:
            填充后的数据
        """
        if date_column not in df.columns:
            logger.warning(f"列 {date_column} 不存在")
            return df
        
        # 确保日期列是datetime类型
        df = df.copy()
        df[date_column] = pd.to_datetime(df[date_column])
        
        # 设置日期为索引
        df = df.set_index(date_column).sort_index()
        
        # 生成完整日期范围
        date_range = pd.date_range(start=df.index.min(), 
                                   end=df.index.max(), 
                                   freq=freq)
        
        # 重新索引并前向填充
        df_filled = df.reindex(date_range)
        
        # 只对价格数据前向填充，成交量填0
        price_cols = ['open', 'high', 'low', 'close']
        volume_cols = ['volume', 'amount']
        
        for col in df_filled.columns:
            if col in price_cols:
                df_filled[col] = df_filled[col].fillna(method='ffill')
            elif col in volume_cols:
                df_filled[col] = df_filled[col].fillna(0)
        
        # 重置索引
        df_filled = df_filled.reset_index()
        df_filled = df_filled.rename(columns={'index': date_column})
        
        added_count = len(df_filled) - len(df)
        if added_count > 0:
            logger.info(f"填充 {added_count} 个缺失日期")
        
        return df_filled
    
    @staticmethod
    def validate_stock_data(df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        验证股票数据完整性和有效性
        
        Args:
            df: 股票数据
            
        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []
        
        # 检查必需列
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            errors.append(f"缺少必需列: {missing_cols}")
        
        if errors:
            return False, errors
        
        # 检查负值
        for col in ['open', 'high', 'low', 'close', 'volume']:
            if (df[col] < 0).any():
                errors.append(f"列 {col} 包含负值")
        
        # 检查价格关系
        if (df['high'] < df['low']).any():
            errors.append("存在 high < low 的情况")
        
        if ((df['close'] > df['high']) | (df['close'] < df['low'])).any():
            errors.append("存在 close 超出 [low, high] 范围的情况")
        
        # 检查成交量异常
        if df['volume'].max() > df['volume'].median() * 100:
            errors.append("成交量存在极端异常值")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    @staticmethod
    def clean_stock_data(df: pd.DataFrame, 
                        remove_outliers: bool = True,
                        fill_missing: bool = True) -> pd.DataFrame:
        """
        股票数据的完整清洗流程
        
        Args:
            df: 原始股票数据
            remove_outliers: 是否删除异常值
            fill_missing: 是否填充缺失值
            
        Returns:
            清洗后的数据
        """
        logger.info("开始股票数据清洗流程")
        
        # 1. 删除重复数据
        df_cleaned = DataCleaner.remove_duplicates(df, subset=['ts_code', 'trade_date'])
        
        # 2. 处理缺失值
        if fill_missing:
            df_cleaned = DataCleaner.handle_missing_values(
                df_cleaned, 
                method='ffill',
                columns=['open', 'high', 'low', 'close']
            )
            df_cleaned = DataCleaner.handle_missing_values(
                df_cleaned, 
                method='fill',
                fill_value=0,
                columns=['volume', 'amount']
            )
        
        # 3. 修复价格数据
        df_cleaned = DataCleaner.fix_price_data(df_cleaned)
        
        # 4. 删除或截断异常值
        if remove_outliers:
            # 对价格列使用截断
            price_cols = ['open', 'high', 'low', 'close']
            df_cleaned = DataCleaner.clip_outliers(
                df_cleaned, 
                columns=price_cols,
                lower_percentile=0.001,
                upper_percentile=0.999
            )
        
        # 5. 验证数据
        is_valid, errors = DataCleaner.validate_stock_data(df_cleaned)
        if not is_valid:
            logger.warning(f"数据验证失败: {errors}")
        else:
            logger.info("数据验证通过")
        
        logger.info(f"清洗完成，数据行数: {len(df)} -> {len(df_cleaned)}")
        
        return df_cleaned


# 便捷函数
def clean_stock_data(df: pd.DataFrame, **kwargs) -> pd.DataFrame:
    """
    清洗股票数据的便捷函数
    
    Args:
        df: 原始数据
        **kwargs: 传递给 DataCleaner.clean_stock_data 的参数
        
    Returns:
        清洗后的数据
    """
    return DataCleaner.clean_stock_data(df, **kwargs)


def validate_data(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """
    验证数据的便捷函数
    
    Args:
        df: 待验证的数据
        
    Returns:
        (是否有效, 错误信息列表)
    """
    return DataCleaner.validate_stock_data(df)


if __name__ == "__main__":
    # 测试代码
    print("测试数据清洗功能\n")
    
    # 创建测试数据
    np.random.seed(42)
    dates = pd.date_range('2023-01-01', periods=100)
    
    df = pd.DataFrame({
        'ts_code': ['000001.SZ'] * 100,
        'trade_date': dates,
        'open': 10 + np.random.randn(100).cumsum(),
        'high': 11 + np.random.randn(100).cumsum(),
        'low': 9 + np.random.randn(100).cumsum(),
        'close': 10 + np.random.randn(100).cumsum(),
        'volume': np.random.randint(1000, 10000, 100)
    })
    
    # 添加一些问题数据
    df.loc[5, 'close'] = np.nan  # 缺失值
    df.loc[10, 'high'] = df.loc[10, 'low'] - 1  # high < low
    df.loc[15, 'volume'] = -100  # 负值
    df = pd.concat([df, df.iloc[0:1]], ignore_index=True)  # 重复数据
    
    print(f"原始数据: {len(df)} 行")
    
    # 验证数据
    is_valid, errors = validate_data(df)
    print(f"\n原始数据验证: {'通过' if is_valid else '失败'}")
    if errors:
        for error in errors:
            print(f"  - {error}")
    
    # 清洗数据
    df_cleaned = clean_stock_data(df)
    print(f"\n清洗后数据: {len(df_cleaned)} 行")
    
    # 再次验证
    is_valid, errors = validate_data(df_cleaned)
    print(f"\n清洗后数据验证: {'通过' if is_valid else '失败'}")
    if errors:
        for error in errors:
            print(f"  - {error}")
