"""
回测演示脚本
演示如何使用回测引擎测试交易策略
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
import pandas as pd

from src.data.data_manager import data_manager
from src.strategies.dual_ma_strategy import DualMAStrategy
from src.strategies.macd_strategy import MACDStrategy
from src.backtest.backtest_engine import BacktestEngine, BacktestConfig
from src.utils.logger import logger


def run_backtest_demo():
    """运行回测演示"""
    logger.info("=" * 60)
    logger.info("开始回测演示")
    logger.info("=" * 60)
    
    # 1. 选择股票和日期范围
    stock_codes = ['600519.SH', '000858.SZ', '601318.SH']  # 贵州茅台、五粮液、中国平安
    end_date = datetime.now().strftime('%Y%m%d')
    start_date = (datetime.now() - timedelta(days=365)).strftime('%Y%m%d')
    
    logger.info(f"回测股票: {stock_codes}")
    logger.info(f"回测期间: {start_date} - {end_date}")
    
    # 2. 获取历史数据
    logger.info("正在获取历史数据...")
    data = {}
    
    for code in stock_codes:
        try:
            df = data_manager.get_stock_daily(code, start_date, end_date)
            if df is not None and not df.empty:
                data[code] = df
                logger.info(f"  {code}: {len(df)} 条数据")
        except Exception as e:
            logger.error(f"获取 {code} 数据失败: {e}")
    
    if not data:
        logger.error("未获取到任何数据，退出演示")
        return
    
    # 3. 创建策略实例
    strategies = [
        DualMAStrategy(short_window=5, long_window=20, name="双均线5-20"),
        DualMAStrategy(short_window=10, long_window=30, name="双均线10-30"),
        MACDStrategy(name="标准MACD")
    ]
    
    # 4. 配置回测参数
    config = BacktestConfig(
        initial_cash=100000.0,
        commission=0.0003,
        stamp_tax=0.001,
        max_position_pct=0.3
    )
    
    # 5. 运行回测
    results = []
    
    for strategy in strategies:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"回测策略: {strategy.name}")
        logger.info(f"{'=' * 60}")
        
        # 创建回测引擎
        engine = BacktestEngine(strategy, config)
        
        # 运行回测
        result = engine.run(data, start_date, end_date)
        results.append({
            'strategy': strategy.name,
            'result': result
        })
        
        # 输出结果
        metrics = result['metrics']
        logger.info(f"\n回测结果:")
        logger.info(f"  总收益率: {metrics.get('total_return', 0) * 100:.2f}%")
        logger.info(f"  年化收益率: {metrics.get('annual_return', 0) * 100:.2f}%")
        logger.info(f"  夏普比率: {metrics.get('sharpe_ratio', 0):.2f}")
        logger.info(f"  最大回撤: {metrics.get('max_drawdown', 0) * 100:.2f}%")
        logger.info(f"  胜率: {metrics.get('win_rate', 0) * 100:.2f}%")
        logger.info(f"  总交易次数: {metrics.get('total_trades', 0)}")
        logger.info(f"  最终净值: {metrics.get('final_value', 0):.2f}")
    
    # 6. 对比各策略表现
    logger.info(f"\n{'=' * 60}")
    logger.info("策略对比")
    logger.info(f"{'=' * 60}")
    
    comparison = pd.DataFrame([
        {
            '策略': r['strategy'],
            '总收益率': f"{r['result']['metrics'].get('total_return', 0) * 100:.2f}%",
            '年化收益率': f"{r['result']['metrics'].get('annual_return', 0) * 100:.2f}%",
            '夏普比率': f"{r['result']['metrics'].get('sharpe_ratio', 0):.2f}",
            '最大回撤': f"{r['result']['metrics'].get('max_drawdown', 0) * 100:.2f}%",
            '交易次数': r['result']['metrics'].get('total_trades', 0)
        }
        for r in results
    ])
    
    logger.info(f"\n{comparison.to_string(index=False)}")
    
    logger.info(f"\n{'=' * 60}")
    logger.info("回测演示完成")
    logger.info(f"{'=' * 60}")


if __name__ == '__main__':
    try:
        run_backtest_demo()
    except Exception as e:
        logger.error(f"回测演示失败: {e}", exc_info=True)
