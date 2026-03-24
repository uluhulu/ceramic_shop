"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
        path("admin/", admin.site.urls),

    # Главная страница теперь живет здесь
    path('', views.index, name='index'),

    # Ваши CRUD пути для бронирований
    path('bookings/', views.BookingListView.as_view(), name='booking_list'),
    path('bookings/new/', views.BookingCreateView.as_view(), name='booking_create'),
    path('bookings/<int:pk>/edit/', views.BookingUpdateView.as_view(), name='booking_edit'),
    path('bookings/<int:pk>/delete/', views.BookingDeleteView.as_view(), name='booking_delete'),

   # Каталог (список товаров)
    path('catalog/', views.catalog_view, name='catalog'),
    
    # Детальная карточка товара (используем primary key - pk)
    path('catalog/<int:pk>/', views.product_detail_view, name='product_detail'),
    path('categories/', views.category_list, name='category_list'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)