from django.shortcuts import redirect, render, get_object_or_404
from django.utils import timezone
from store.models import Product, Order, Category, Booking
from django.db.models import Count
from django import forms
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from store.models import Booking
from store.forms import BookingForm
from django.contrib import messages

def index(request):
    # 1. НОВИНКИ (order_by): Сортируем по дате добавления (убывание) и берем первые 4
    # Убедись, что в модели Product есть поле created_at или поменяй на 'id'
    new_arrivals = Product.objects.order_by('-created_at')[:4]

    # 2. АГРЕГАЦИЯ (annotate + Count): Считаем товары в каждой категории
    # Это позволит вывести виджет "Категории" со счетчиками
    categories_stats = Category.objects.annotate(products_count=Count('product'))

    # 3. COUNT: Общее количество товаров для виджета статистики
    total_products = Product.objects.count()
    
    # 4. EXISTS: Проверка наличия новых заказов и товаров со скидкой
    has_new_orders = Order.objects.filter(status='new').exists()
    has_sale = Product.objects.filter(price__lt=1000).exists()

    # Собираем всё в context
    context = {
        'new_arrivals': new_arrivals,       # Для виджета новинок
        'categories_stats': categories_stats, # Для виджета категорий
        'total_products': total_products,
        'total_categories': Category.objects.count(),
        'active_bookings': Booking.objects.filter(status='new').count(),
        'now': timezone.now(),
        'has_new_orders': has_new_orders,
        'has_sale': has_sale,
    }
    return render(request, 'index.html', context)

def category_list(request):
    # annotate добавляет поле 'items_count' к каждому объекту в QuerySet
    # Это аналог GROUP BY в SQL
    categories = Category.objects.annotate(items_count=Count('product'))
    
    return render(request, 'categories.html', {'categories': categories})

def catalog_view(request):
    # Базовый QuerySet
    base_queryset = Product.objects.select_related('category').prefetch_related('glazes')

    # --- ЗАДАНИЕ: values() ---
    # Получаем данные в виде списка СЛОВАРЕЙ. 
    # Это удобно, если нам нужно передать данные в JavaScript или просто сэкономить память,
    # не создавая полноценные объекты моделей со всеми их методами.
    fast_products_data = base_queryset.values('name', 'price') 
    # Результат будет таким: [{'name': 'Ваза', 'price': 1000}, ...]

    # --- ЗАДАНИЕ: values_list() ---
    # Получаем данные в виде списка КОРТЕЖЕЙ.
    # flat=True превращает список кортежей с одним элементом в простой список значений.
    all_product_names = base_queryset.values_list('name', flat=True)
    # Результат будет таким: ['Ваза', 'Тарелка', 'Горшок']

    # Для обычного вывода на страницу используем стандартный QuerySet
    products = base_queryset.all()

    # Получаем текст поиска из URL (например, ?q=ваза)
    query = request.GET.get('q')

    if query:
        # ЗАДАНИЕ: __icontains (Регистронезависимый поиск)
        # Найдет "Ваза", "ваза", "ВАЗА" — это удобно для обычного пользователя
        products_icontains = base_queryset.filter(name__icontains=query)

        # ЗАДАНИЕ: __contains (Регистрозависимый поиск)
        # Найдет ТОЛЬКО точное совпадение (например, только "Ваза")
        # В SQLite для кириллицы они часто работают одинаково, но в Postgres разница огромна
        products_contains = base_queryset.filter(name__contains=query)

        # Для отображения на странице используем icontains как основной
        products = products_icontains
    else:
        products = base_queryset.available()

    return render(request, 'store/catalog.html', {
        'products': products,
        'query': query
    })

def product_detail_view(request, pk):
    try:
        # Пытаемся получить товар с предзагрузкой категории
        product = Product.objects.select_related('category').prefetch_related('glazes').get(pk=pk)
    except Product.DoesNotExist:
        # ПРИМЕР: Редирект, если товар не найден (несуществующий объект)
        messages.error(request, "Товар не найден или был удален.")
        return redirect('catalog') # Возвращаем пользователя в каталог
    
    return render(request, 'store/product_detail.html', {'product': product})
def user_orders(request):
    # ПРИМЕР 3: Фильтрация для безопасности
    # Если пользователь авторизован, фильтруем заказы по нему
    if request.user.is_authenticated:
        orders = Order.objects.filter(user=request.user).order_by('-order_date')
    else:
        orders = []
        
    return render(request, 'store/orders.html', {'orders': orders})

# 1. READ: Список всех записей
class BookingListView(ListView):
    model = Booking
    template_name = 'booking_list.html'
    context_object_name = 'bookings'

# 2. CREATE: Создание новой записи
class BookingCreateView(CreateView):
    model = Booking
    form_class = BookingForm
    template_name = 'booking_form.html'
    success_url = reverse_lazy('booking_list')

# 3. UPDATE: Редактирование записи
class BookingUpdateView(UpdateView):
    model = Booking
    form_class = BookingForm
    template_name = 'booking_form.html'
    success_url = reverse_lazy('booking_list')

# 4. DELETE: Удаление записи
class BookingDeleteView(DeleteView):
    model = Booking
    template_name = 'booking_confirm_delete.html'
    success_url = reverse_lazy('booking_list')