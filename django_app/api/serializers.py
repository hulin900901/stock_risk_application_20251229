"""
API序列化器 - 用于数据序列化和验证
"""
from rest_framework import serializers
from datetime import datetime


class UserSerializer(serializers.Serializer):
    """用户序列化器"""
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class StockBasicSerializer(serializers.Serializer):
    """股票基础信息序列化器"""
    ts_code = serializers.CharField(max_length=20)
    symbol = serializers.CharField(max_length=10)
    name = serializers.CharField(max_length=100)
    industry = serializers.CharField(max_length=50, required=False)
    list_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(default=True)


class StockDailySerializer(serializers.Serializer):
    """股票日线数据序列化器"""
    ts_code = serializers.CharField(max_length=20)
    trade_date = serializers.DateField()
    open = serializers.DecimalField(max_digits=10, decimal_places=2)
    high = serializers.DecimalField(max_digits=10, decimal_places=2)
    low = serializers.DecimalField(max_digits=10, decimal_places=2)
    close = serializers.DecimalField(max_digits=10, decimal_places=2)
    volume = serializers.DecimalField(max_digits=20, decimal_places=2)
    amount = serializers.DecimalField(max_digits=20, decimal_places=2)


class StrategySerializer(serializers.Serializer):
    """策略序列化器"""
    id = serializers.IntegerField(read_only=True)
    user_id = serializers.IntegerField(required=False)
    name = serializers.CharField(max_length=100)
    strategy_type = serializers.CharField(max_length=50)
    parameters = serializers.JSONField()
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=['active', 'inactive', 'testing'], default='testing')
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class BacktestRecordSerializer(serializers.Serializer):
    """回测记录序列化器"""
    id = serializers.IntegerField(read_only=True)
    strategy_id = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    initial_cash = serializers.DecimalField(max_digits=15, decimal_places=2)
    final_value = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    total_return = serializers.DecimalField(max_digits=10, decimal_places=4, read_only=True)
    annual_return = serializers.DecimalField(max_digits=10, decimal_places=4, read_only=True)
    sharpe_ratio = serializers.DecimalField(max_digits=10, decimal_places=4, read_only=True)
    max_drawdown = serializers.DecimalField(max_digits=10, decimal_places=4, read_only=True)
    win_rate = serializers.DecimalField(max_digits=5, decimal_places=4, read_only=True)
    total_trades = serializers.IntegerField(read_only=True)
    status = serializers.ChoiceField(choices=['pending', 'running', 'completed', 'failed'], default='pending')
    created_at = serializers.DateTimeField(read_only=True)


class TradeOrderSerializer(serializers.Serializer):
    """交易订单序列化器"""
    id = serializers.IntegerField(read_only=True)
    strategy_id = serializers.IntegerField()
    ts_code = serializers.CharField(max_length=20)
    order_type = serializers.ChoiceField(choices=['buy', 'sell'])
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    quantity = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    status = serializers.ChoiceField(
        choices=['pending', 'submitted', 'filled', 'partial_filled', 'cancelled', 'rejected'],
        default='pending'
    )
    created_at = serializers.DateTimeField(read_only=True)
    filled_at = serializers.DateTimeField(read_only=True, allow_null=True)


class PositionSerializer(serializers.Serializer):
    """持仓序列化器"""
    id = serializers.IntegerField(read_only=True)
    strategy_id = serializers.IntegerField()
    ts_code = serializers.CharField(max_length=20)
    quantity = serializers.IntegerField()
    cost_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    current_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    market_value = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    profit_loss = serializers.DecimalField(max_digits=15, decimal_places=2, read_only=True)
    profit_loss_pct = serializers.DecimalField(max_digits=10, decimal_places=4, read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class PerformanceMetricsSerializer(serializers.Serializer):
    """绩效指标序列化器"""
    strategy_id = serializers.IntegerField()
    date = serializers.DateField()
    total_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    cash = serializers.DecimalField(max_digits=15, decimal_places=2)
    position_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    daily_return = serializers.DecimalField(max_digits=10, decimal_places=4)
    cumulative_return = serializers.DecimalField(max_digits=10, decimal_places=4)
    sharpe_ratio = serializers.DecimalField(max_digits=10, decimal_places=4)
    max_drawdown = serializers.DecimalField(max_digits=10, decimal_places=4)


class AlertRecordSerializer(serializers.Serializer):
    """预警记录序列化器"""
    id = serializers.IntegerField(read_only=True)
    alert_type = serializers.CharField(max_length=50)
    level = serializers.ChoiceField(choices=['info', 'warning', 'error', 'critical'])
    title = serializers.CharField(max_length=200)
    message = serializers.CharField()
    is_sent = serializers.BooleanField(default=False)
    created_at = serializers.DateTimeField(read_only=True)


class BacktestCreateSerializer(serializers.Serializer):
    """创建回测任务序列化器"""
    strategy_type = serializers.CharField(max_length=50)
    ts_codes = serializers.ListField(child=serializers.CharField(max_length=20))
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    initial_cash = serializers.DecimalField(max_digits=15, decimal_places=2, default=100000)
    parameters = serializers.JSONField(required=False, default=dict)


class StrategyPerformanceSummarySerializer(serializers.Serializer):
    """策略绩效汇总序列化器"""
    strategy_id = serializers.IntegerField()
    strategy_name = serializers.CharField()
    total_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_return = serializers.DecimalField(max_digits=10, decimal_places=4)
    annual_return = serializers.DecimalField(max_digits=10, decimal_places=4)
    sharpe_ratio = serializers.DecimalField(max_digits=10, decimal_places=4)
    max_drawdown = serializers.DecimalField(max_digits=10, decimal_places=4)
    win_rate = serializers.DecimalField(max_digits=5, decimal_places=4)
    total_trades = serializers.IntegerField()
    position_count = serializers.IntegerField()


class OptimizationRequestSerializer(serializers.Serializer):
    """参数优化请求序列化器"""
    strategy_type = serializers.CharField(max_length=50)
    ts_codes = serializers.ListField(child=serializers.CharField(max_length=20))
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    initial_cash = serializers.DecimalField(max_digits=15, decimal_places=2, default=100000)
    parameter_ranges = serializers.JSONField()  # {"short_window": [3, 10], "long_window": [15, 30]}
    optimization_method = serializers.ChoiceField(choices=['grid', 'genetic'], default='grid')
    optimization_target = serializers.ChoiceField(
        choices=['sharpe_ratio', 'total_return', 'max_drawdown'],
        default='sharpe_ratio'
    )
