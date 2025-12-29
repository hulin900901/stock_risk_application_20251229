"""
API ViewSets for Stock Trading System
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate

from src.data.data_manager import data_manager
from src.strategies import DualMAStrategy, MACDStrategy
from src.backtest import BacktestEngine, BacktestConfig
from src.risk import RiskChecker, PositionManager
from src.monitor import SystemMonitor, StrategyMonitor


class AuthViewSet(viewsets.ViewSet):
    """认证相关API"""
    
    permission_classes = [AllowAny]
    
    @action(detail=False, methods=['post'])
    def login(self, request):
        """用户登录"""
        username = request.data.get('username')
        password = request.data.get('password')
        
        user = authenticate(username=username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user_id': user.id,
                'username': user.username
            })
        
        return Response(
            {'error': '用户名或密码错误'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def logout(self, request):
        """用户登出"""
        request.user.auth_token.delete()
        return Response({'message': '登出成功'})
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def profile(self, request):
        """获取用户信息"""
        return Response({
            'id': request.user.id,
            'username': request.user.username,
            'email': request.user.email
        })


class StockDataViewSet(viewsets.ViewSet):
    """股票数据API"""
    
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """获取股票列表"""
        try:
            stocks = data_manager.get_stock_list()
            if stocks is not None:
                return Response({
                    'count': len(stocks),
                    'data': stocks.head(100).to_dict('records')
                })
            return Response({'error': '获取数据失败'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def daily(self, request, pk=None):
        """获取日线数据"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        try:
            data = data_manager.get_stock_daily(pk, start_date, end_date)
            if data is not None:
                return Response({
                    'ts_code': pk,
                    'count': len(data),
                    'data': data.to_dict('records')
                })
            return Response({'error': '获取数据失败'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def realtime(self, request, pk=None):
        """获取实时行情"""
        try:
            data = data_manager.get_stock_realtime(pk)
            if data is not None and not data.empty:
                return Response(data.iloc[0].to_dict())
            return Response({'error': '获取数据失败'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class StrategyViewSet(viewsets.ViewSet):
    """策略管理API"""
    
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """获取策略列表"""
        strategies = [
            {
                'id': 1,
                'name': '双均线策略',
                'type': 'DualMA',
                'status': 'active',
                'description': '基于短期和长期均线交叉的交易策略'
            },
            {
                'id': 2,
                'name': 'MACD策略',
                'type': 'MACD',
                'status': 'active',
                'description': '基于MACD指标的交易策略'
            }
        ]
        return Response({'count': len(strategies), 'results': strategies})
    
    def retrieve(self, request, pk=None):
        """获取策略详情"""
        # 这里简化返回模拟数据
        return Response({
            'id': pk,
            'name': '双均线策略',
            'type': 'DualMA',
            'parameters': {
                'short_window': 5,
                'long_window': 20
            },
            'status': 'active'
        })


class BacktestViewSet(viewsets.ViewSet):
    """回测管理API"""
    
    permission_classes = [IsAuthenticated]
    
    def create(self, request):
        """创建回测任务"""
        strategy_type = request.data.get('strategy_type', 'DualMA')
        ts_codes = request.data.get('ts_codes', [])
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        initial_cash = request.data.get('initial_cash', 100000)
        
        try:
            # 获取数据
            data = {}
            for code in ts_codes:
                df = data_manager.get_stock_daily(code, start_date, end_date)
                if df is not None:
                    data[code] = df
            
            # 创建策略
            if strategy_type == 'DualMA':
                strategy = DualMAStrategy(short_window=5, long_window=20)
            else:
                strategy = MACDStrategy()
            
            # 运行回测
            config = BacktestConfig(initial_cash=initial_cash)
            engine = BacktestEngine(strategy, config)
            result = engine.run(data, start_date, end_date)
            
            return Response({
                'id': 1,
                'status': 'completed',
                'metrics': result['metrics'],
                'total_trades': len(result['trades'])
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def list(self, request):
        """获取回测列表"""
        return Response({
            'count': 0,
            'results': []
        })


class PositionViewSet(viewsets.ViewSet):
    """持仓管理API"""
    
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """获取持仓列表"""
        # 模拟数据
        positions = []
        return Response({'count': len(positions), 'results': positions})
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """获取持仓汇总"""
        return Response({
            'total_value': 100000,
            'cash': 50000,
            'market_value': 50000,
            'profit_loss': 0,
            'position_count': 0
        })


class OrderViewSet(viewsets.ViewSet):
    """订单管理API"""
    
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """获取订单列表"""
        return Response({'count': 0, 'results': []})
    
    def create(self, request):
        """创建订单"""
        ts_code = request.data.get('ts_code')
        order_type = request.data.get('order_type')
        quantity = request.data.get('quantity')
        price = request.data.get('price')
        
        # 风险检查
        checker = RiskChecker()
        order = {
            'ts_code': ts_code,
            'signal': order_type,
            'quantity': quantity,
            'price': price
        }
        account = {
            'cash': 100000,
            'total_value': 100000
        }
        
        check_result = checker.check_order(order, account)
        
        if not check_result.passed:
            return Response({
                'error': '风险检查未通过',
                'messages': check_result.messages
            }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'id': 1,
            'ts_code': ts_code,
            'order_type': order_type,
            'quantity': quantity,
            'price': price,
            'status': 'pending'
        }, status=status.HTTP_201_CREATED)


class MonitorViewSet(viewsets.ViewSet):
    """监控API"""
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def system(self, request):
        """获取系统状态"""
        monitor = SystemMonitor()
        metrics = monitor.collect_metrics()
        
        return Response({
            'cpu_percent': metrics['cpu']['percent'],
            'memory_percent': metrics['memory']['percent'],
            'disk_percent': metrics['disk']['percent']
        })
    
    @action(detail=False, methods=['get'])
    def strategies(self, request):
        """获取策略状态"""
        return Response({
            'count': 0,
            'strategies': []
        })
    
    @action(detail=False, methods=['get'])
    def alerts(self, request):
        """获取告警列表"""
        monitor = SystemMonitor()
        alerts = monitor.get_alerts()
        
        return Response({
            'count': len(alerts),
            'alerts': alerts
        })
