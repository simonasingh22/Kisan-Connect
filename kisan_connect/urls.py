"""Root URL configuration for Kisan Connect (SIH 26132)."""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from django.views.decorators.http import require_GET


@require_GET
def health_check_view(_request):
    return HttpResponse('ok', content_type='text/plain')

urlpatterns = [
    path('health/', health_check_view, name='health'),
    path('django-admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('', include('marketplace.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
