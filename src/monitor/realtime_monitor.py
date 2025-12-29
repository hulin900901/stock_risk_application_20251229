"""
实时市场监控模块 - 监控市场实时行情和异常
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
from src.utils.logger import get_logger
from src.monitor.alert_notifier import AlertNotifier

logger = get_logger(__name__)


class RealtimeMonitor:
    """
    实时市场监控器
    
    监控市场实时行情、异常波动、交易量等
    """
    
    def __init__(self, check_interval: int = 5):
        """
        初始化
        
        Args:
            check_interval: 检查间隔（秒）
        """
        self.check_interval = check_interval
        self.notifier = AlertNotifier()
        
        # 行情数据缓存
        self.price_history = defaultdict(lambda: deque(maxlen=100))
        self.volume_history = defaultdict(lambda: deque(maxlen=100))
        self.last_prices = {}
        
        # 异常事件记录
        self.anomaly_events = []
        
        # 监控阈值
        self.thresholds = {
            'price_change': 0.05,      # 价格波动阈值 5%
            'volume_spike': 3.0,       # 成交量激增倍数
            'rapid_change': 0.03,      # 快速变化阈值 3%
            'rapid_period': 60,        # 快速变化时间窗口（秒）
        }
    
    def set_threshold(self, key: str, value: float):
        """
        设置监控阈值
        
        Args:
            key: 阈值类型
            value: 阈值
        """
        self.thresholds[key] = value
        logger.info(f"设置阈值: {key} = {value}")
    
    def update_quote(self, symbol: str, price: float, volume: float):
        """
        更新行情数据
        
        Args:
            symbol: 股票代码
            price: 最新价格
            volume: 成交量
        """
        timestamp = datetime.now()
        
        # 更新历史数据
        self.price_history[symbol].append((timestamp, price))
        self.volume_history[symbol].append((timestamp, volume))
        
        # 更新最新价格
        self.last_prices[symbol] = {
            'price': price,
            'volume': volume,
            'timestamp': timestamp
        }
    
    def check_price_anomaly(self, symbol: str) -> List[Dict]:
        """
        检查价格异常
        
        Args:
            symbol: 股票代码
            
        Returns:
            异常事件列表
        """
        anomalies = []
        
        if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
            return anomalies
        
        prices = list(self.price_history[symbol])
        current_time, current_price = prices[-1]
        
        # 1. 检查与前一个价格的变化
        if len(prices) >= 2:
            _, prev_price = prices[-2]
            change_pct = (current_price - prev_price) / prev_price
            
            if abs(change_pct) >= self.thresholds['price_change']:
                anomalies.append({
                    'type': 'large_price_change',
                    'symbol': symbol,
                    'level': 'warning',
                    'message': f"价格大幅波动: {change_pct:.2%}",
                    'change_pct': change_pct,
                    'timestamp': current_time
                })
        
        # 2. 检查快速变化（短时间内的累积变化）
        rapid_period = self.thresholds['rapid_period']
        cutoff_time = current_time - timedelta(seconds=rapid_period)
        
        rapid_prices = [p for t, p in prices if t >= cutoff_time]
        if len(rapid_prices) >= 2:
            rapid_change = (rapid_prices[-1] - rapid_prices[0]) / rapid_prices[0]
            
            if abs(rapid_change) >= self.thresholds['rapid_change']:
                anomalies.append({
                    'type': 'rapid_price_change',
                    'symbol': symbol,
                    'level': 'critical',
                    'message': f"价格快速变化: {rapid_change:.2%} (在{rapid_period}秒内)",
                    'change_pct': rapid_change,
                    'period': rapid_period,
                    'timestamp': current_time
                })
        
        return anomalies
    
    def check_volume_anomaly(self, symbol: str) -> List[Dict]:
        """
        检查成交量异常
        
        Args:
            symbol: 股票代码
            
        Returns:
            异常事件列表
        """
        anomalies = []
        
        if symbol not in self.volume_history or len(self.volume_history[symbol]) < 10:
            return anomalies
        
        volumes = [v for _, v in list(self.volume_history[symbol])]
        current_volume = volumes[-1]
        
        # 计算平均成交量（排除当前值）
        avg_volume = sum(volumes[:-1]) / len(volumes[:-1])
        
        # 检查成交量激增
        if avg_volume > 0:
            volume_ratio = current_volume / avg_volume
            
            if volume_ratio >= self.thresholds['volume_spike']:
                anomalies.append({
                    'type': 'volume_spike',
                    'symbol': symbol,
                    'level': 'warning',
                    'message': f"成交量激增: {volume_ratio:.1f}倍于平均值",
                    'volume_ratio': volume_ratio,
                    'timestamp': datetime.now()
                })
        
        return anomalies
    
    def check_symbol(self, symbol: str) -> List[Dict]:
        """
        检查单个股票的所有异常
        
        Args:
            symbol: 股票代码
            
        Returns:
            异常事件列表
        """
        anomalies = []
        
        # 检查价格异常
        price_anomalies = self.check_price_anomaly(symbol)
        anomalies.extend(price_anomalies)
        
        # 检查成交量异常
        volume_anomalies = self.check_volume_anomaly(symbol)
        anomalies.extend(volume_anomalies)
        
        # 记录异常事件
        for anomaly in anomalies:
            self.anomaly_events.append(anomaly)
            
            # 发送告警
            if anomaly['level'] == 'critical':
                self._send_alert(anomaly)
        
        # 限制事件历史大小
        if len(self.anomaly_events) > 1000:
            self.anomaly_events = self.anomaly_events[-1000:]
        
        return anomalies
    
    def check_all_symbols(self) -> Dict[str, List[Dict]]:
        """
        检查所有监控的股票
        
        Returns:
            异常事件字典 {股票代码: 异常列表}
        """
        results = {}
        
        for symbol in self.last_prices.keys():
            anomalies = self.check_symbol(symbol)
            if anomalies:
                results[symbol] = anomalies
        
        return results
    
    def get_market_summary(self) -> Dict:
        """
        获取市场监控摘要
        
        Returns:
            市场摘要
        """
        total_symbols = len(self.last_prices)
        
        # 统计异常数量
        recent_cutoff = datetime.now() - timedelta(minutes=5)
        recent_anomalies = [
            e for e in self.anomaly_events 
            if e['timestamp'] >= recent_cutoff
        ]
        
        anomaly_counts = defaultdict(int)
        for anomaly in recent_anomalies:
            anomaly_counts[anomaly['type']] += 1
        
        # 计算市场活跃度
        active_symbols = sum(
            1 for symbol, data in self.last_prices.items()
            if (datetime.now() - data['timestamp']).seconds < 60
        )
        
        return {
            'total_symbols': total_symbols,
            'active_symbols': active_symbols,
            'recent_anomalies': len(recent_anomalies),
            'anomaly_breakdown': dict(anomaly_counts),
            'timestamp': datetime.now()
        }
    
    def get_symbol_stats(self, symbol: str) -> Optional[Dict]:
        """
        获取股票统计信息
        
        Args:
            symbol: 股票代码
            
        Returns:
            统计信息
        """
        if symbol not in self.price_history:
            return None
        
        prices = [p for _, p in list(self.price_history[symbol])]
        volumes = [v for _, v in list(self.volume_history[symbol])]
        
        if not prices:
            return None
        
        return {
            'symbol': symbol,
            'current_price': prices[-1],
            'min_price': min(prices),
            'max_price': max(prices),
            'avg_price': sum(prices) / len(prices),
            'price_std': self._calculate_std(prices),
            'avg_volume': sum(volumes) / len(volumes) if volumes else 0,
            'data_points': len(prices),
            'last_update': self.last_prices[symbol]['timestamp']
        }
    
    def get_top_movers(self, limit: int = 10) -> List[Dict]:
        """
        获取涨跌幅最大的股票
        
        Args:
            limit: 返回数量
            
        Returns:
            股票列表
        """
        movers = []
        
        for symbol in self.price_history.keys():
            prices = list(self.price_history[symbol])
            if len(prices) < 2:
                continue
            
            _, first_price = prices[0]
            _, last_price = prices[-1]
            change_pct = (last_price - first_price) / first_price
            
            movers.append({
                'symbol': symbol,
                'change_pct': change_pct,
                'first_price': first_price,
                'last_price': last_price
            })
        
        # 按涨跌幅排序
        movers.sort(key=lambda x: abs(x['change_pct']), reverse=True)
        return movers[:limit]
    
    def get_anomaly_history(self, 
                           symbol: Optional[str] = None, 
                           limit: int = 100) -> List[Dict]:
        """
        获取异常事件历史
        
        Args:
            symbol: 股票代码，None表示所有股票
            limit: 返回数量
            
        Returns:
            异常事件列表
        """
        events = self.anomaly_events
        
        if symbol:
            events = [e for e in events if e['symbol'] == symbol]
        
        # 按时间倒序
        events = sorted(events, key=lambda x: x['timestamp'], reverse=True)
        return events[:limit]
    
    def clear_history(self, symbol: Optional[str] = None):
        """
        清除历史数据
        
        Args:
            symbol: 股票代码，None表示清除所有
        """
        if symbol:
            self.price_history.pop(symbol, None)
            self.volume_history.pop(symbol, None)
            self.last_prices.pop(symbol, None)
        else:
            self.price_history.clear()
            self.volume_history.clear()
            self.last_prices.clear()
            self.anomaly_events.clear()
        
        logger.info(f"清除历史数据: {symbol or '所有'}")
    
    def _calculate_std(self, values: List[float]) -> float:
        """计算标准差"""
        if len(values) < 2:
            return 0.0
        
        avg = sum(values) / len(values)
        variance = sum((x - avg) ** 2 for x in values) / len(values)
        return variance ** 0.5
    
    def _send_alert(self, anomaly: Dict):
        """
        发送异常告警
        
        Args:
            anomaly: 异常事件
        """
        try:
            message = f"市场异常: {anomaly['symbol']}\n{anomaly['message']}"
            self.notifier.send_notification(
                'market_anomaly', 
                message, 
                anomaly['level']
            )
        except Exception as e:
            logger.error(f"发送告警失败: {e}")
    
    def start_monitoring(self):
        """启动持续监控"""
        logger.info("启动实时市场监控")
        
        while True:
            try:
                results = self.check_all_symbols()
                
                if results:
                    total_anomalies = sum(len(a) for a in results.values())
                    logger.info(f"发现 {total_anomalies} 个异常事件")
                
                time.sleep(self.check_interval)
                
            except KeyboardInterrupt:
                logger.info("停止监控")
                break
            except Exception as e:
                logger.error(f"监控异常: {e}")
                time.sleep(self.check_interval)


# 便捷函数
def create_realtime_monitor(check_interval: int = 5) -> RealtimeMonitor:
    """
    创建实时市场监控器
    
    Args:
        check_interval: 检查间隔（秒）
        
    Returns:
        监控器实例
    """
    return RealtimeMonitor(check_interval)


if __name__ == "__main__":
    # 测试代码
    import random
    
    print("实时市场监控测试\n")
    
    monitor = create_realtime_monitor(check_interval=1)
    
    # 设置阈值
    monitor.set_threshold('price_change', 0.03)
    monitor.set_threshold('volume_spike', 2.0)
    
    # 模拟行情数据
    symbols = ['000001.SZ', '600000.SH', '000002.SZ']
    base_prices = {s: 10.0 for s in symbols}
    
    print("模拟行情更新...")
    for i in range(20):
        for symbol in symbols:
            # 随机价格波动
            change = random.uniform(-0.05, 0.05)
            if random.random() < 0.1:  # 10%概率大幅波动
                change *= 2
            
            base_prices[symbol] *= (1 + change)
            volume = random.randint(1000, 10000)
            
            # 随机成交量激增
            if random.random() < 0.05:  # 5%概率
                volume *= 5
            
            monitor.update_quote(symbol, base_prices[symbol], volume)
        
        # 检查异常
        anomalies = monitor.check_all_symbols()
        if anomalies:
            for symbol, events in anomalies.items():
                for event in events:
                    print(f"[{event['level'].upper()}] {event['message']}")
        
        time.sleep(0.5)
    
    # 获取市场摘要
    print("\n市场摘要:")
    summary = monitor.get_market_summary()
    print(f"  监控股票数: {summary['total_symbols']}")
    print(f"  活跃股票数: {summary['active_symbols']}")
    print(f"  近期异常: {summary['recent_anomalies']}")
    print(f"  异常分布: {summary['anomaly_breakdown']}")
    
    # 获取涨跌幅榜
    print("\n涨跌幅TOP:")
    movers = monitor.get_top_movers(limit=3)
    for mover in movers:
        print(f"  {mover['symbol']}: {mover['change_pct']:.2%}")
