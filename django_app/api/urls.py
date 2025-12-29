"""
API URL Configuration
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AuthViewSet,
    StockDataViewSet,
    StrategyViewSet,
    BacktestViewSet,
    PositionViewSet,
    OrderViewSet,
    PerformanceViewSet,
    DashboardViewSet,
    MonitorViewSet,
    ChartViewSet,
    OptimizationViewSet,
    UserManagementViewSet,
    DataManagementViewSet
)

# Create router
router = DefaultRouter()

# Register viewsets
router.register(r'auth', AuthViewSet, basename='auth')
router.register(r'stocks', StockDataViewSet, basename='stock')
router.register(r'strategies', StrategyViewSet, basename='strategy')
router.register(r'backtests', BacktestViewSet, basename='backtest')
router.register(r'positions', PositionViewSet, basename='position')
router.register(r'orders', OrderViewSet, basename='order')
router.register(r'performance', PerformanceViewSet, basename='performance')
router.register(r'dashboard', DashboardViewSet, basename='dashboard')
router.register(r'monitor', MonitorViewSet, basename='monitor')
router.register(r'charts', ChartViewSet, basename='chart')
router.register(r'optimization', OptimizationViewSet, basename='optimization')
router.register(r'users', UserManagementViewSet, basename='user')
router.register(r'data-management', DataManagementViewSet, basename='data-management')

urlpatterns = [
    path('', include(router.urls)),
]
