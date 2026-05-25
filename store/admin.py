import io
import os
from pyexpat.errors import messages
from django.contrib import admin
from django.utils import timezone
from django.utils.safestring import mark_safe
from datetime import timedelta
from .models import Category, Glaze, Product, Staff, Booking, Order, Workplace, ProductGlazeRecipe
from django.utils.html import format_html
from decimal import Decimal

# Добавляем F для расчетов внутри базы и models для корректного обращения
from django.db import models 
from django.db.models import Avg, Count, Sum, F
from django.http import FileResponse
from reportlab.pdfgen import canvas
from reportlab.pdfbase import ttfonts, pdfmetrics

# Функция для применения скидки
@admin.action(description="Назначить скидку 15%% на выбранные товары")
def apply_discount(modeladmin, request, queryset):
    for product in queryset:
        # Уменьшаем цену на 15%
        product.price = product.price * Decimal('0.85')
        product.save()
    
    modeladmin.message_user(
        request, 
        f"Цена обновлена для {queryset.count()} товаров.", 
        messages.SUCCESS
    )

# Функция для печати ценников (PDF)
@admin.action(description="Скачать ценники (PDF)")
def download_price_tags(modeladmin, request, queryset):
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)
    
    # Настройка шрифта (используйте Helvetica, если нет arial.ttf, 
    # но пишите заголовки на латинице для надежности)
    p.setFont("Helvetica-Bold", 14)
    
    y = 800
    for obj in queryset:
        # Рисуем рамку ценника
        p.rect(50, y-60, 300, 80) 
        
        # Название товара
        p.setFont("Helvetica-Bold", 12)
        p.drawString(60, y, f"Product: {obj.name}")
        
        # Цена
        p.setFont("Helvetica", 20)
        p.drawString(60, y-40, f"{obj.price} RUB")
        
        y -= 100 # Смещаемся вниз для следующего ценника
        
        if y < 100: # Переход на новую страницу
            p.showPage()
            y = 800
            
    p.showPage()
    p.save()
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename='price_tags.pdf')

@admin.action(description="Сформировать PDF-отчет")
def export_to_pdf(modeladmin, request, queryset):
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)
    
    # --- РЕГИСТРАЦИЯ РУССКОГО ШРИФТА ---
    # Убедитесь, что файл arial.ttf лежит в папке с manage.py
    font_path = "arial.ttf" 
    if os.path.exists(font_path):
        pdfmetrics.registerFont(ttfonts.TTFont('ArialCustom', font_path))
        p.setFont("ArialCustom", 12)
    else:
        # Если файла нет, используем стандартный (будут квадратики)
        p.setFont("Helvetica", 12)
    # ----------------------------------

    y = 800
    p.drawString(100, y, "ОТЧЕТ ПО ВЫБРАННЫМ ТОВАРАМ")
    y -= 40

    for obj in queryset:
        # Теперь русские буквы будут отображаться корректно
        line = f"Товар: {obj.name} | Цена: {obj.price} руб."
        p.drawString(100, y, line)
        y -= 30
        
        if y < 50:
            p.showPage()
            p.setFont("ArialCustom", 12) # Не забываем ставить шрифт на новой странице
            y = 800

    p.showPage()
    p.save()
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename='catalog_report.pdf')
class GlazeRecipeInline(admin.TabularInline):
    model = ProductGlazeRecipe
    extra = 1  
    verbose_name = "Используемая глазурь"
    verbose_name_plural = "Состав глазурей (рецепт)"
    
    # Добавляем raw_id_fields для связи с глазурью
    # Это уберет тяжелый выпадающий список и ускорит загрузку страницы товара
    raw_id_fields = ('glaze',)
@admin.register(Workplace)
class WorkplaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_electric', 'load_indicator')

    @admin.display(description='Загрузка (записей)')
    def load_indicator(self, obj):
        # Считаем количество будущих записей для этого места
        count = obj.booking_set.filter(booking_date__gte=timezone.now()).count()
        
        if count == 0:
            color = "#ccc" # Свободен
        elif count < 5:
            color = "#28a745" # Малая нагрузка
        else:
            color = "#dc3545" # Высокая нагрузка
            
        return format_html(
            '<div style="display: flex; align-items: center;">'
            '<div style="width: 12px; height: 12px; background: {}; border-radius: 50%; margin-right: 8px;"></div>'
            '{} записей'
            '</div>',
            color, count
        )
# 1. Inline для записей (удобно смотреть историю клиента или мастера)
class BookingInline(admin.TabularInline):
    model = Booking
    extra = 0
    raw_id_fields = ('user', 'staff')
    fields = ('user', 'guest_name', 'booking_date', 'status')
    
@admin.action(description="Установить скидку 20%% (UPDATE)")
def apply_20_percent_discount(modeladmin, request, queryset):
    updated_count = queryset.update(price=F('price') * 0.8)
    modeladmin.message_user(request, f"Обновлено товаров: {updated_count}", messages.SUCCESS)

@admin.action(description="Удалить выбранные (DELETE)")
def mass_delete_products(modeladmin, request, queryset):
    count = queryset.count()
    queryset.delete()
    modeladmin.message_user(request, f"Удалено объектов: {count}", messages.WARNING)
# 2. Товары с отображением состава
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    # Добавляем 'storage_info' и 'price_with_discount' в список
    inlines = [GlazeRecipeInline]
    actions = [
        apply_20_percent_discount, 
        mass_delete_products, 
        export_to_pdf, 
        download_price_tags
    ]
    list_display = ('name', 'category', 'price', 'price_with_discount', 'storage_info', 'stock_qty','external_link')
    list_filter = ('category', 'created_at') # Фильтр по дате теперь возможен
    search_fields = ('name', 'category__name')
    raw_id_fields = ('category',)

    @admin.display(description='Статус склада')
    def storage_info(self, obj):
        days_on_shelf = (timezone.now() - obj.created_at).days
        if days_on_shelf <= 7:
            return format_html('<span style="color: green;">🆕 Новинка ({} дн.)</span>', days_on_shelf)
        elif days_on_shelf > 30:
            return format_html('<span style="color: red;">⚠️ Залежался ({} дн.)</span>', days_on_shelf)
        # Для всех остальных (от 8 до 30 дней) тоже добавим иконку и стиль
        return format_html('<span style="color: #666;">📦 На складе ({} дн.)</span>', days_on_shelf)

    @admin.display(description='Цена по акции')
    def price_with_discount(self, obj):
        days_on_shelf = (timezone.now() - obj.created_at).days
        if days_on_shelf > 30:
            new_price = float(obj.price) * 0.85
            return format_html('<b style="color: #d9534f;">{:.2f} ₽</b>', new_price)
        return "-"

    @admin.display(description='Глазурей в составе')
    def show_glaze_count(self, obj):
        # ЗАДАНИЕ: count()
        return obj.glazes.count()
    
    def changelist_view(self, request, extra_context=None):
        # 1. Получаем стандартный ответ от Django
        response = super().changelist_view(request, extra_context=extra_context)

        # Проверяем, что это успешный ответ с данными (TemplateResponse)
        if hasattr(response, 'context_data'):
            try:
                # 'cl' (ChangeList) содержит текущий QuerySet с учетом всех фильтров и поиска
                qs = response.context_data['cl'].queryset
                
                # ИСПОЛЬЗОВАНИЕ:
                # Агрегируем среднюю цену (SQL AVG)
                avg_val = qs.aggregate(avg=Avg('price'))['avg'] or 0
                
                # Вызываем  метод из ProductManager для подсчета остатков (SQL SUM)
                total_inventory = qs.get_total_inventory_value()

                # Выводим информацию в виде системного сообщения в админке
                info_message = (
                    f"📊 Аналитика текущего списка: "
                    f"Средняя цена: {avg_val:.2f} ₽ | "
                    f"Общая стоимость склада: {total_inventory:,.2f} ₽"
                )
                self.message_user(request, info_message, level='info')

                # Добавляем данные в контекст (если захочешь править HTML-шаблон)
                response.context_data.update({
                    'avg_price': avg_val,
                    'total_inventory': total_inventory,
                })
                
            except (AttributeError, KeyError):
                pass

        return response
# 3. Умный список глазурей с графиком расхода
@admin.register(Glaze)
class GlazeAdmin(admin.ModelAdmin):
    list_display = ('color_name', 'stock_weight', 'price_per_kg', 'consumption_indicator')
    list_editable = ('price_per_kg',) # Позволяет менять цену прямо в списке!
    readonly_fields = ('consumption_indicator',) 
    search_fields = ('color_name',)
    
    @admin.display(description='Динамика расхода (30д)')
    def consumption_indicator(self, obj):
        # Логика: сколько раз товары с этой глазурью заказывали за месяц
        last_month = timezone.now() - timedelta(days=30)
        
        # Считаем продажи через связь Order -> Product -> Glaze
        # (Предполагается, что в Order есть ManyToManyField 'products')
        usage_count = Product.objects.filter(
            glazes=obj, 
            order__order_date__gte=last_month
        ).distinct().count()
        
        # Визуальный индикатор
        limit = 20  # Порог, после которого глазурь считается "популярной"
        width = min((usage_count / limit) * 100, 100)
        
        # Меняем цвет: если расход большой, а остаток маленький — красный
        color = "#28a745" # Зеленый (ок)
        if usage_count > 15: color = "#ffc107" # Желтый (внимание)
        if obj.stock_weight < 1.0: color = "#dc3545" # Красный (критично)

        return mark_safe(f'''
            <div style="width: 100px; background: #e9ecef; border-radius: 10px; height: 12px; border: 1px solid #ccc;">
                <div style="width: {width}%; background: {color}; height: 100%; border-radius: 8px;"></div>
            </div>
            <small style="color: #666;">Использовано: {usage_count} раз</small>
        ''')

    actions = ['export_as_report']

    @admin.action(description='Сформировать план закупок (CSV)')
    def export_as_report(self, request, queryset):
        self.message_user(request, "Отчет сформирован. Проверьте глазури с критическим остатком.")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    # 1. Список колонок (важно, чтобы все имена ниже были определены как методы)
    list_display = (
        'id', 'day_of_week', 'time_range', 'workplace', 
        'display_client', 'display_staff', 'booking_status_icon', 'status'
    )
    
    # 2. Фильтры и поиск
    list_filter = (
        ('booking_date', admin.DateFieldListFilter), 
        'workplace', 
        'staff', 
        'status'
    )
    search_fields = ('user__username', 'guest_name', 'guest_phone')
    date_hierarchy = 'booking_date' 
    raw_id_fields = ('user', 'staff')

    # 3. Настройка формы редактирования
    fieldsets = (
        ('Клиент', {
            'fields': ('user', 'guest_name', 'guest_phone')
        }),
        ('Ресурсы и Время', {
            'fields': ('workplace', 'staff', 'booking_date', 'status'),
        }),
    )

    # --- МЕТОДЫ ДЛЯ ОТОБРАЖЕНИЯ (list_display) ---

    @admin.display(description='День')
    def day_of_week(self, obj):
        if not obj.booking_date: return "-"
        days = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
        day_num = obj.booking_date.weekday()
        color = "#d9534f" if day_num >= 5 else "#5bc0de"
        return format_html('<strong style="color: {};">{}</strong>', color, days[day_num])

    @admin.display(description='Интервал (2ч)')
    def time_range(self, obj):
        if not obj.booking_date: return "-"
        start = obj.booking_date
        end = start + timedelta(hours=2)
        # Приводим к местному времени, если в настройках USE_TZ = True
        current_start = timezone.localtime(start)
        current_end = timezone.localtime(end)
        return f"{current_start.strftime('%H:%M')} — {current_end.strftime('%H:%M')}"

    @admin.display(description='Состояние')
    def booking_status_icon(self, obj):
        if not obj.booking_date: return "-"
        now = timezone.now()
        end = obj.booking_date + timedelta(hours=2)
        
        if obj.status == 'cancelled':
            return format_html('<span style="color: #999;">Отменено</span>')
        if obj.booking_date <= now <= end:
            return format_html('<b style="color: #3c763d;">{}</b>', '● В ПРОЦЕССЕ')
        return "Ожидается" if now < obj.booking_date else "Завершено"

    @admin.display(description='Клиент')
    def display_client(self, obj):
        if obj.user:
            return f"👤 {obj.user.username}"
        return f"📞 {obj.guest_name}"

    @admin.display(description='Мастер')
    def display_staff(self, obj):
        if obj.staff:
            return obj.staff.name
        return mark_safe('<span style="color: #999;">🛠 Сам-но</span>')

    # --- ДЕЙСТВИЯ ---
    actions = ['move_to_next_day']

    @admin.action(description='📅 Перенести на завтра')
    def move_to_next_day(self, request, queryset):
        for booking in queryset:
            booking.booking_date += timedelta(days=1)
            booking.save()

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    # Добавляем кастомные колонки: прибыль и статус-бейдж
    list_display = ('id', 'user', 'formatted_total', 'profitability', 'status_badge', 'urgency_indicator','order_date', 'display_products')
    raw_id_fields = ('user',)
    date_hierarchy = 'order_date'
    readonly_fields = ('order_date', 'updated_at', 'products')    # Тот самый удобный виджет для выбора товаров


    @admin.display(description='Товары в заказе')
    def display_products(self, obj):
        # Собираем названия всех товаров в одну строку через запятую
        # Благодаря вашему prefetch_related в get_queryset, это не создаст N+1 запросов!
        products = obj.products.all()
        if not products:
            return "—"
        
        # Выводим первые 3 товара, чтобы колонка не была слишком длинной
        names = [p.name for p in products[:3]]
        html = ", ".join(names)
        
        if products.count() > 3:
            html += f" (+ еще {products.count() - 3})"
            
        return html

    def get_queryset(self, request):
        # Используем select_related для юзера и prefetch_related для цепочки Товар -> Глазури
        return super().get_queryset(request).select_related('user').prefetch_related(
            'products', 
            'products__glazes'
        )
    
    # Позволяет фильтровать по дате прямо в списке
    list_filter = ('order_date', 'user')
    @admin.display(description='Срочность')
    def urgency_indicator(self, obj):
        if not obj.order_date:
            return "—"

        now = timezone.now()
        diff = now - obj.order_date
        
        if obj.status == 'new':
            if diff > timedelta(hours=24):
                # Передаем строку как аргумент после запятой!
                return format_html('<span style="color: red;">{}</span>', f"🚨 Просрочено ({diff.days} дн.)")
            elif diff > timedelta(hours=2):
                # Даже если текст простой, передаем его аргументом
                return format_html('<span style="color: orange;">{}</span>', "⏳ В очереди")
            return "✅ Новый"
        
        return "—"

    @admin.display(description='Чистая прибыль')
    def profitability(self, obj):
        # 1. Считаем всё строго в числах (float или Decimal)
        total_revenue = float(obj.total_sum)
        total_cost = 0
        
        # Важно: используем .all(), чтобы не было лишних запросов
        for product in obj.products.all():
            for glaze in product.glazes.all():
                total_cost += 0.05 * float(glaze.price_per_kg)
        
        profit = total_revenue - total_cost
        
        # 2. Сначала форматируем число в обычную строку
        profit_str = f"{profit:.2f} ₽"
        
        # 3. Выбираем цвет
        color = "#28a745" if profit > (total_revenue * 0.5) else "#dc3545"

        # 4. И только теперь упаковываем в HTML
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, profit_str
        )

    @admin.display(description='Сумма')
    def formatted_total(self, obj):
        # Подготавливаем строку заранее
        amount_str = f"{obj.total_sum:.2f} ₽"
        return format_html('<b>{}</b>', amount_str)

    @admin.display(description='Статус')
    def status_badge(self, obj):
        # Настраиваем цвета для каждого статуса
        colors = {
            'new': '#ffc107',      # Желтый
            'paid': '#28a745',     # Зеленый
            'shipped': '#17a2b8',  # Голубой
            'cancelled': '#dc3545' # Красный
        }
        
        color = colors.get(obj.status, '#6c757d')
        # get_status_display() — это магия Django, которая превращает 'paid' в 'Оплачен'
        label = obj.get_status_display() 
        
        return format_html(
            '<span style="background: {}; color: white; padding: 5px 12px; border-radius: 15px; font-weight: bold; font-size: 11px;">{}</span>',
            color, label
        )

    # Экшен для печати (имитация)
    actions = ['print_invoice']

    @admin.action(description='Сформировать накладную для склада')
    def print_invoice(self, request, queryset):
        count = queryset.count()
        self.message_user(request, f"Сформировано {count} накладных. Печать запущена.")

# 1. Создаем класс "вкладыша" для товаров
class ProductInline(admin.TabularInline): # TabularInline выводит товары компактной таблицей
    model = Product
    extra = 0
    # Заменяем stock на stock_qty
    fields = ('name', 'price', 'stock_qty') 
    readonly_fields = ('name', 'price', 'stock_qty') 
    can_delete = False

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'product_count', 'total_value')
    inlines = [ProductInline]

    @admin.display(description='Кол-во товаров')
    def product_count(self, obj):
        return obj.product_set.count()

    @admin.display(description='Общая стоимость остатков')
    def total_value(self, obj):
        # Считаем сумму (Цена * Количество) для всех товаров в категории
        total = obj.product_set.aggregate(
            total=Sum(models.F('price') * models.F('stock_qty'))
        )['total'] or 0
        return f"{total} руб."

class BookingStaffInline(admin.TabularInline):
    model = Booking
    extra = 0
    # Здесь используем те поля, которые точно есть в модели Booking
    fields = ('booking_date', 'workplace', 'status')
    readonly_fields = ('booking_date', 'workplace', 'status')
    verbose_name = "Запись"
    verbose_name_plural = "Расписание (записи к мастеру)"
    ordering = ('-booking_date',)

@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    # Заменили 'role' на 'specialty'
    list_display = ('name', 'specialty', 'work_status', 'weekly_load')
    # Добавляем поиск по имени и специализации
    search_fields = ('name', 'specialty')
    inlines = [BookingStaffInline]

    def get_queryset(self, request):
        # Используем annotate, чтобы сразу приклеить количество записей к каждому мастеру
        # Это избавляет нас от N+1 запросов в списке
        queryset = super().get_queryset(request)
        return queryset.annotate(_bookings_count=Count('bookings'))

    @admin.display(description='Всего записей', ordering='_bookings_count')
    def total_bookings_count(self, obj):
        return obj._bookings_count

    @admin.display(description='Статус сейчас')
    def work_status(self, obj):
        now = timezone.now()
        is_busy = Booking.objects.filter(
            staff=obj,
            booking_date__lte=now,
            booking_date__gt=now - timedelta(hours=2),
            status='confirmed'
        ).exists()

        if is_busy:
            return format_html(
                '<span style="background: #f2dede; color: #a94442; padding: 3px 10px; border-radius: 10px; font-weight: bold;">{}</span>',
                '🔴 НА ЗАНЯТИИ'
            )
        return format_html(
            '<span style="background: #dff0d8; color: #3c763d; padding: 3px 10px; border-radius: 10px;">{}</span>',
            '🟢 СВОБОДЕН'
        )

    @admin.display(description='Загрузка (часов/нед)')
    def weekly_load(self, obj):
        # Определяем начало недели
        start_of_week = timezone.now().date() - timedelta(days=timezone.now().weekday())
        
        # ИСПОЛЬЗУЕМ RELATED_NAME:
        # Вместо обращения к модели Booking, мы идем через связь 'bookings'
        count = obj.bookings.filter(
            booking_date__date__gte=start_of_week,
            status='confirmed'
        ).count()
        
        hours = count * 2
        color = "#f0ad4e" if hours >= 30 else "#5bc0de"
        
        return format_html(
            '<b style="color: {};">{} ч.</b>', 
            color, hours
        )
    
