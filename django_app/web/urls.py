from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

app_name = 'web'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('stocks/', views.stocks, name='stocks'),
    path('strategies/', views.strategies, name='strategies'),
    path('backtest/', views.backtest, name='backtest'),
    path('positions/', views.positions, name='positions'),
    path('rankings/', views.rankings, name='rankings'),
    path('orders/', views.orders, name='orders'),
    path('stock-picker/', views.stock_picker, name='stock_picker'),
    path('favorites/', views.favorites, name='favorites'),
    path('users/', views.user_management, name='user_management'),
    path('data-management/', views.data_management, name='data_management'),
    # API接口
    path('api/dashboard-stats/', views.api_dashboard_stats, name='api_dashboard_stats'),
    path('api/positions-data/', views.api_positions_data, name='api_positions_data'),
    path('api/orders-data/', views.api_orders_data, name='api_orders_data'),
    # 认证
    path('login/', auth_views.LoginView.as_view(template_name='web/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
]
