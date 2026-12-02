from django.contrib import admin
from django.urls import path, include
from dashboard.views import home

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('', include('dashboard.urls')),
]

handler404 = 'dashboard.error_views.custom_404'
handler500 = 'dashboard.error_views.custom_500'
handler403 = 'dashboard.error_views.custom_403'
