"""
回测结果可视化模块 - 生成回测报告和图表
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
from src.utils.logger import get_logger

logger = get_logger(__name__)

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


class BacktestVisualizer:
    """
    回测结果可视化器
    
    生成各种回测图表和报告
    """
    
    def __init__(self, results: Dict):
        """
        初始化
        
        Args:
            results: 回测结果字典
        """
        self.results = results
        self.equity_curve = results.get('equity_curve', pd.DataFrame())
        self.trades = results.get('trades', [])
        self.metrics = results.get('metrics', {})
    
    def plot_equity_curve(self, 
                         figsize: tuple = (12, 6),
                         save_path: Optional[str] = None) -> plt.Figure:
        """
        绘制权益曲线
        
        Args:
            figsize: 图表大小
            save_path: 保存路径
            
        Returns:
            matplotlib图表对象
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        if self.equity_curve.empty:
            logger.warning("权益曲线数据为空")
            return fig
        
        # 绘制权益曲线
        ax.plot(self.equity_curve.index, 
                self.equity_curve['equity'], 
                label='策略权益', 
                linewidth=2)
        
        # 如果有基准数据，绘制基准曲线
        if 'benchmark' in self.equity_curve.columns:
            ax.plot(self.equity_curve.index, 
                   self.equity_curve['benchmark'], 
                   label='基准', 
                   linewidth=2, 
                   alpha=0.7)
        
        ax.set_xlabel('日期')
        ax.set_ylabel('权益')
        ax.set_title('权益曲线', fontsize=14, fontweight='bold')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        # 格式化日期
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"权益曲线已保存: {save_path}")
        
        return fig
    
    def plot_drawdown(self, 
                     figsize: tuple = (12, 6),
                     save_path: Optional[str] = None) -> plt.Figure:
        """
        绘制回撤曲线
        
        Args:
            figsize: 图表大小
            save_path: 保存路径
            
        Returns:
            matplotlib图表对象
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        if self.equity_curve.empty:
            logger.warning("回撤数据为空")
            return fig
        
        # 计算回撤
        equity = self.equity_curve['equity']
        running_max = equity.expanding().max()
        drawdown = (equity - running_max) / running_max
        
        # 绘制回撤
        ax.fill_between(drawdown.index, 
                        drawdown * 100, 
                        0, 
                        color='red', 
                        alpha=0.3)
        ax.plot(drawdown.index, 
               drawdown * 100, 
               color='red', 
               linewidth=1)
        
        ax.set_xlabel('日期')
        ax.set_ylabel('回撤 (%)')
        ax.set_title('回撤曲线', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        
        # 标注最大回撤
        max_dd_idx = drawdown.idxmin()
        max_dd_value = drawdown.min()
        ax.annotate(f'最大回撤: {max_dd_value*100:.2f}%',
                   xy=(max_dd_idx, max_dd_value*100),
                   xytext=(10, -30),
                   textcoords='offset points',
                   bbox=dict(boxstyle='round,pad=0.5', fc='yellow', alpha=0.7),
                   arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
        
        # 格式化日期
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"回撤曲线已保存: {save_path}")
        
        return fig
    
    def plot_returns_distribution(self, 
                                 figsize: tuple = (12, 6),
                                 save_path: Optional[str] = None) -> plt.Figure:
        """
        绘制收益率分布
        
        Args:
            figsize: 图表大小
            save_path: 保存路径
            
        Returns:
            matplotlib图表对象
        """
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)
        
        if self.equity_curve.empty:
            logger.warning("收益率数据为空")
            return fig
        
        # 计算日收益率
        daily_returns = self.equity_curve['equity'].pct_change().dropna()
        
        # 直方图
        ax1.hist(daily_returns * 100, bins=50, edgecolor='black', alpha=0.7)
        ax1.set_xlabel('日收益率 (%)')
        ax1.set_ylabel('频数')
        ax1.set_title('收益率分布直方图', fontweight='bold')
        ax1.axvline(x=0, color='red', linestyle='--', linewidth=1)
        ax1.grid(True, alpha=0.3)
        
        # Q-Q图
        from scipy import stats
        stats.probplot(daily_returns, dist="norm", plot=ax2)
        ax2.set_title('正态Q-Q图', fontweight='bold')
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"收益率分布已保存: {save_path}")
        
        return fig
    
    def plot_monthly_returns(self, 
                           figsize: tuple = (14, 8),
                           save_path: Optional[str] = None) -> plt.Figure:
        """
        绘制月度收益热力图
        
        Args:
            figsize: 图表大小
            save_path: 保存路径
            
        Returns:
            matplotlib图表对象
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        if self.equity_curve.empty:
            logger.warning("月度收益数据为空")
            return fig
        
        # 计算月度收益
        equity = self.equity_curve['equity'].resample('M').last()
        monthly_returns = equity.pct_change().dropna()
        
        # 重组为年-月矩阵
        monthly_returns_pivot = pd.DataFrame({
            'year': monthly_returns.index.year,
            'month': monthly_returns.index.month,
            'return': monthly_returns.values
        }).pivot(index='year', columns='month', values='return')
        
        # 绘制热力图
        im = ax.imshow(monthly_returns_pivot * 100, 
                      cmap='RdYlGn', 
                      aspect='auto',
                      vmin=-10, vmax=10)
        
        # 设置坐标轴
        ax.set_xticks(np.arange(len(monthly_returns_pivot.columns)))
        ax.set_yticks(np.arange(len(monthly_returns_pivot.index)))
        ax.set_xticklabels(monthly_returns_pivot.columns)
        ax.set_yticklabels(monthly_returns_pivot.index)
        
        ax.set_xlabel('月份')
        ax.set_ylabel('年份')
        ax.set_title('月度收益热力图 (%)', fontsize=14, fontweight='bold')
        
        # 添加数值标注
        for i in range(len(monthly_returns_pivot.index)):
            for j in range(len(monthly_returns_pivot.columns)):
                value = monthly_returns_pivot.iloc[i, j]
                if not pd.isna(value):
                    text = ax.text(j, i, f'{value*100:.1f}',
                                 ha="center", va="center", color="black", fontsize=8)
        
        # 添加颜色条
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label('收益率 (%)', rotation=270, labelpad=15)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"月度收益热力图已保存: {save_path}")
        
        return fig
    
    def plot_trade_analysis(self, 
                           figsize: tuple = (12, 10),
                           save_path: Optional[str] = None) -> plt.Figure:
        """
        绘制交易分析图
        
        Args:
            figsize: 图表大小
            save_path: 保存路径
            
        Returns:
            matplotlib图表对象
        """
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=figsize)
        
        if not self.trades:
            logger.warning("交易数据为空")
            return fig
        
        trades_df = pd.DataFrame(self.trades)
        
        # 1. 盈亏分布
        if 'profit' in trades_df.columns:
            profits = trades_df['profit']
            ax1.hist([profits[profits > 0], profits[profits < 0]], 
                    bins=30, 
                    label=['盈利', '亏损'],
                    color=['green', 'red'],
                    alpha=0.7)
            ax1.set_xlabel('盈亏金额')
            ax1.set_ylabel('交易次数')
            ax1.set_title('交易盈亏分布', fontweight='bold')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
        
        # 2. 累积盈亏
        if 'profit' in trades_df.columns:
            cumulative_profit = trades_df['profit'].cumsum()
            ax2.plot(range(len(cumulative_profit)), cumulative_profit, linewidth=2)
            ax2.fill_between(range(len(cumulative_profit)), 
                            cumulative_profit, 
                            0, 
                            alpha=0.3)
            ax2.set_xlabel('交易序号')
            ax2.set_ylabel('累积盈亏')
            ax2.set_title('累积盈亏曲线', fontweight='bold')
            ax2.grid(True, alpha=0.3)
        
        # 3. 持仓时间分布
        if 'holding_days' in trades_df.columns:
            ax3.hist(trades_df['holding_days'], bins=30, edgecolor='black', alpha=0.7)
            ax3.set_xlabel('持仓天数')
            ax3.set_ylabel('交易次数')
            ax3.set_title('持仓时间分布', fontweight='bold')
            ax3.grid(True, alpha=0.3)
        
        # 4. 胜率统计
        if 'profit' in trades_df.columns:
            win_trades = len(trades_df[trades_df['profit'] > 0])
            loss_trades = len(trades_df[trades_df['profit'] < 0])
            
            ax4.pie([win_trades, loss_trades], 
                   labels=['盈利交易', '亏损交易'],
                   colors=['green', 'red'],
                   autopct='%1.1f%%',
                   startangle=90)
            ax4.set_title(f'胜率: {win_trades/(win_trades+loss_trades)*100:.1f}%', 
                         fontweight='bold')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"交易分析图已保存: {save_path}")
        
        return fig
    
    def plot_all(self, save_dir: Optional[str] = None) -> Dict[str, plt.Figure]:
        """
        生成所有图表
        
        Args:
            save_dir: 保存目录
            
        Returns:
            图表字典
        """
        figures = {}
        
        if save_dir and not os.path.exists(save_dir):
            os.makedirs(save_dir)
        
        # 权益曲线
        save_path = os.path.join(save_dir, 'equity_curve.png') if save_dir else None
        figures['equity_curve'] = self.plot_equity_curve(save_path=save_path)
        
        # 回撤曲线
        save_path = os.path.join(save_dir, 'drawdown.png') if save_dir else None
        figures['drawdown'] = self.plot_drawdown(save_path=save_path)
        
        # 收益率分布
        save_path = os.path.join(save_dir, 'returns_dist.png') if save_dir else None
        figures['returns_dist'] = self.plot_returns_distribution(save_path=save_path)
        
        # 月度收益
        save_path = os.path.join(save_dir, 'monthly_returns.png') if save_dir else None
        figures['monthly_returns'] = self.plot_monthly_returns(save_path=save_path)
        
        # 交易分析
        save_path = os.path.join(save_dir, 'trade_analysis.png') if save_dir else None
        figures['trade_analysis'] = self.plot_trade_analysis(save_path=save_path)
        
        logger.info(f"生成了 {len(figures)} 个图表")
        
        return figures
    
    def generate_report(self, save_path: Optional[str] = None) -> str:
        """
        生成文本报告
        
        Args:
            save_path: 保存路径
            
        Returns:
            报告文本
        """
        report_lines = [
            "=" * 60,
            "回测结果报告".center(60),
            "=" * 60,
            "",
            "一、基本信息",
            "-" * 60,
        ]
        
        # 添加指标
        if self.metrics:
            report_lines.append(f"总收益率: {self.metrics.get('total_return', 0)*100:.2f}%")
            report_lines.append(f"年化收益率: {self.metrics.get('annual_return', 0)*100:.2f}%")
            report_lines.append(f"夏普比率: {self.metrics.get('sharpe_ratio', 0):.2f}")
            report_lines.append(f"最大回撤: {self.metrics.get('max_drawdown', 0)*100:.2f}%")
            report_lines.append(f"胜率: {self.metrics.get('win_rate', 0)*100:.2f}%")
            report_lines.append(f"盈亏比: {self.metrics.get('profit_loss_ratio', 0):.2f}")
            report_lines.append("")
        
        # 交易统计
        if self.trades:
            trades_df = pd.DataFrame(self.trades)
            report_lines.extend([
                "二、交易统计",
                "-" * 60,
                f"总交易次数: {len(self.trades)}",
                f"盈利交易: {len(trades_df[trades_df['profit'] > 0])}",
                f"亏损交易: {len(trades_df[trades_df['profit'] < 0])}",
                f"平均盈利: {trades_df[trades_df['profit'] > 0]['profit'].mean():.2f}",
                f"平均亏损: {trades_df[trades_df['profit'] < 0]['profit'].mean():.2f}",
                f"平均持仓天数: {trades_df.get('holding_days', pd.Series([0])).mean():.1f}",
                ""
            ])
        
        report_lines.extend([
            "=" * 60,
            f"报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60
        ])
        
        report_text = "\n".join(report_lines)
        
        if save_path:
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(report_text)
            logger.info(f"报告已保存: {save_path}")
        
        return report_text


# 便捷函数
def visualize_backtest(results: Dict, save_dir: Optional[str] = None) -> BacktestVisualizer:
    """
    可视化回测结果
    
    Args:
        results: 回测结果
        save_dir: 保存目录
        
    Returns:
        可视化器实例
    """
    visualizer = BacktestVisualizer(results)
    visualizer.plot_all(save_dir=save_dir)
    return visualizer


if __name__ == "__main__":
    # 测试代码
    print("回测可视化测试\n")
    
    # 创建模拟数据
    dates = pd.date_range('2023-01-01', periods=252, freq='D')
    equity = pd.Series(10000 * (1 + np.random.randn(252).cumsum() * 0.01), index=dates)
    
    trades = [
        {'profit': np.random.randn() * 100, 'holding_days': np.random.randint(1, 30)}
        for _ in range(50)
    ]
    
    results = {
        'equity_curve': pd.DataFrame({'equity': equity}),
        'trades': trades,
        'metrics': {
            'total_return': 0.25,
            'annual_return': 0.25,
            'sharpe_ratio': 1.5,
            'max_drawdown': -0.15,
            'win_rate': 0.55,
            'profit_loss_ratio': 1.8
        }
    }
    
    # 创建可视化器
    visualizer = BacktestVisualizer(results)
    
    # 生成报告
    report = visualizer.generate_report()
    print(report)
    
    # 生成图表
    print("\n生成图表...")
    visualizer.plot_equity_curve()
    visualizer.plot_drawdown()
    
    plt.show()
