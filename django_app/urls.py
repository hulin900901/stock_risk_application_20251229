"""URL Configuration for Stock Trading System."""

from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.urls import path, include
from django.views.generic import RedirectView


def health(request):
    return JsonResponse({'status': 'ok'})


def chrome_devtools_json(request):
    # Chrome sometimes probes this path; return empty JSON to avoid noisy 404 logs.
    return JsonResponse({}, status=200)


def favicon(request):
    # Avoid noisy 404 logs for browsers requesting /favicon.ico
    return HttpResponse(status=204)


urlpatterns = [
    # Root: redirect to Web UI
    path('', RedirectView.as_view(url='/web/', permanent=False)),

    # Legacy shortcuts
    path('stocks/', RedirectView.as_view(url='/web/stocks/', permanent=False)),
    
    # Redirect accounts/login to web login
    path('accounts/login/', RedirectView.as_view(url='/web/login/', permanent=False)),
    
    # Web UI
    path('web/', include('django_app.web.urls', namespace='web')),

    # Health check
    path('health/', health),

    # Common browser probes
    path('favicon.ico', favicon),
    path('.well-known/appspecific/com.chrome.devtools.json', chrome_devtools_json),

    # Admin interface
    path('admin/', admin.site.urls),

    # API routes
    path('api/', include('django_app.api.urls')),

    # Authentication (Browsable API login)
    path('api-auth/', include('rest_framework.urls')),
]
