from django.shortcuts import render


def custom_404(request, exception):
    """Custom 404 Page Not Found handler (never leaks Django debug URLconf)."""
    return render(request, '404.html', status=404)


def custom_500(request):
    """Custom 500 Internal Server Error handler (standalone template, no traceback leak)."""
    return render(request, '500.html', status=500)


def custom_403(request, exception=None):
    """Custom 403 Permission Denied handler."""
    return render(request, '403.html', status=403)
