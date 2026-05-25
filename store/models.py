from datetime import timedelta, timezone
from xml.dom import ValidationErr

from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models.signals import m2m_changed
from decimal import Decimal
from django.forms import ValidationError
from django.utils import timezone
from django.urls import reverse
from django.db.models import Sum, F
from django.core.validators import FileExtensionValidator

class ProductQuerySet(models.QuerySet):
    def available(self):
        # Метод для фильтрации товаров в наличии
        return self.filter(stock_qty__gt=0)

    def new_arrivals(self):
        # Пример: товары, добавленные недавно (нужно поле created_at)
        return self.order_by('-id')[:5]

class Workplace(models.Model):
    name = models.CharField(max_length=100, verbose_name="Название места/круга")
    is_electric = models.BooleanField(default=True, verbose_name="Электрический")

    class Meta:
        verbose_name = "Рабочее место"
        verbose_name_plural = "Рабочие места"

    def __str__(self):
        return self.name
class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name="Название категории")

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self):
        return self.name

class Glaze(models.Model):
    color_name = models.CharField(max_length=100, verbose_name="Цвет/Название")
    stock_weight = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Остаток (кг)")
    # НОВОЕ ПОЛЕ:
    price_per_kg = models.DecimalField(max_digits=10, decimal_places=2, default=1000.00, verbose_name="Цена за кг")
    manufacturer = models.CharField(max_length=150, blank=True, verbose_name="Производитель")

    class Meta:
        verbose_name = "Глазурь"
        verbose_name_plural = "Глазури"
        ordering = ['color_name']  # Сортировка по алфавиту (А-Я)

    def __str__(self):
        return f"{self.color_name} ({self.price_per_kg} ₽/кг)"

class ProductManager(models.Manager):
    def available(self):
        """Возвращает только те товары, которые есть в наличии"""
        return self.filter(stock_qty__gt=0)

    def new_arrivals(self):
        """Возвращает новинки за последние 7 дней"""
        last_week = timezone.now() - timedelta(days=7)
        return self.filter(created_at__gte=last_week)    
    
    def get_total_inventory_value(self):
        # aggregate возвращает словарь: {'total': 123456.00}
        # Используем F-выражение, чтобы перемножить цену на остаток в базе
        result = self.aggregate(
            total=Sum(F('price') * F('stock_qty'))
        )
        return result['total'] or 0

class Product(models.Model):
    name = models.CharField(max_length=200, verbose_name="Наименование")
    # Поле для фото: upload_to создает подпапки по датам, чтобы в одной папке не было миллиона файлов
    image = models.ImageField(
        upload_to='products/', 
        verbose_name="Фото изделия", 
        blank=True, 
        null=True
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Цена")
    stock_qty = models.PositiveIntegerField(default=0, verbose_name="Остаток (шт)")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, verbose_name="Категория")
    manual = models.FileField(
        upload_to='manuals/', 
        blank=True, 
        null=True, 
        verbose_name="Инструкция (PDF)",
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'doc'])]
    )
    external_link = models.URLField(
        max_length=200, 
        blank=True, 
        null=True, 
        verbose_name="Ссылка на видео-обзор или сайт"
    )
    
    # ИЗМЕНЕНИЕ: добавляем параметр through
    glazes = models.ManyToManyField(
        Glaze, 
        through='ProductGlazeRecipe', 
        verbose_name="Состав глазурей", 
        related_name="products"
    )
    created_at = models.DateTimeField(default=timezone.now, verbose_name="Дата добавления")

    objects = ProductQuerySet.as_manager()

    @property
    def image_url(self):
        if self.image and hasattr(self.image, 'url'):
            return self.image.url
        # Возвращает путь к стандартному фото, если свое не загружено
        return static('images/default.jpg')

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ['stock_qty', 'name']

    def __str__(self):
        return self.name
    
# НОВАЯ МОДЕЛЬ: Промежуточная таблица (through)
class ProductGlazeRecipe(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    glaze = models.ForeignKey(Glaze, on_delete=models.CASCADE)
    
    # Дополнительные поля связи
    consumption_grams = models.PositiveIntegerField(verbose_name="Расход на 1 шт (г)")
    layers = models.PositiveSmallIntegerField(default=1, verbose_name="Количество слоев")
    def __str__(self):
    # Мы не идем в другие таблицы, а просто берем ID самой записи
    # Это гарантирует отсутствие ошибок, даже если связи "битые"
        return f"Рецепт глазури (ID: {self.id})"

    class Meta:
        verbose_name = "Рецепт глазуровки"
        unique_together = ('product', 'glaze') # Чтобы не дублировать одну и ту же глазурь в товаре    

class Staff(models.Model):
    name = models.CharField(max_length=150, verbose_name="ФИО Мастера")
    specialty = models.CharField(max_length=100, verbose_name="Специализация")
    last_order_date = models.DateTimeField(null=True, blank=True, verbose_name="Последняя работа")

    class Meta:
        verbose_name = "Мастер"
        verbose_name_plural = "Мастера"

    def __str__(self):
        return self.name
    
    def get_absolute_url(self):
        # Подразумевается name='staff_detail' в urls.py
        return reverse('staff_detail', args=[str(self.id)])
    
class BookingManager(models.Manager):
    def actual(self):
        """Возвращает только будущие записи, которые не отменены"""
        return self.filter(booking_date__gte=timezone.now()).exclude(status='canceled')

    def for_today(self):
        """Записи на сегодня"""
        return self.filter(booking_date__date=timezone.now().date())

class Booking(models.Model):
    STATUS_CHOICES = [
        ('new', 'Новая'), 
        ('done', 'Завершена'), 
        ('canceled', 'Отменена')
    ]

    objects = BookingManager()

    def clean(self):
        # Длительность занятия в вашей студии (2 часа)
        duration = timedelta(hours=2)
        
        # Начало и конец текущей брони, которую мы пытаемся создать
        start_time = self.booking_date
        end_time = start_time + duration

        # Ищем любые записи на этот же круг, которые ПЕРЕСЕКАЮТСЯ с нашим временем
        # Логика: запись А пересекается с записью Б, если:
        # (Начало А < Конец Б) И (Конец А > Начало Б)
        conflicts = Booking.objects.filter(
            workplace=self.workplace,
            booking_date__lt=end_time, # Начало существующей меньше конца нашей
        ).exclude(id=self.id)
        
        # Дополнительная фильтрация по времени окончания существующих записей
        for conflict in conflicts:
            conflict_end = conflict.booking_date + duration
            if start_time < conflict_end:
                raise ValidationError(
                    f"Конфликт! {self.workplace} занят с "
                    f"{conflict.booking_date.strftime('%H:%M')} до "
                    f"{conflict_end.strftime('%H:%M')}."
                )
    # Поле user теперь может быть пустым (для незарегистрированных)
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Аккаунт клиента"
    )
    
    # Поля для гостя (заполняются, если user=None)
    guest_name = models.CharField(
        max_length=255, 
        blank=True, 
        verbose_name="Имя гостя"
    )
    guest_phone = models.CharField(
        max_length=20, 
        blank=True, 
        verbose_name="Телефон гостя"
    )
    workplace = models.ForeignKey(
        Workplace, 
        on_delete=models.CASCADE, 
        verbose_name="Рабочее место (круг)"
    )
    staff = models.ForeignKey(
        'Staff', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='bookings',
        verbose_name="Мастер (коуч)"
    )
    booking_date = models.DateTimeField(verbose_name="Дата и время записи")
    status = models.CharField(
        max_length=10, 
        choices=STATUS_CHOICES, 
        default='new', 
        verbose_name="Статус"
    )

    class Meta:
        verbose_name = "Запись"
        verbose_name_plural = "Записи"

    def __str__(self):
        # Логика отображения: если есть юзер — берем его имя, если нет — имя гостя
        client_name = self.user.username if self.user else f"Гость: {self.guest_name}"
        return f"Запись №{self.id} — {client_name}"
    
    def get_absolute_url(self):
        # Подразумевается name='booking_detail' в urls.py
        return reverse('booking_detail', args=[str(self.id)])

    # Метод для админки, чтобы сразу видеть, кто записался
    @property
    def client_display(self):
        if self.user:
            return f"👤 {self.user.get_full_name() or self.user.username}"
        return f"📞 {self.guest_name} (Гость)"
    
class OrderManager(models.Manager):
    def active(self):
        """Заказы, которые еще не доставлены и не отменены"""
        return self.exclude(status__in=['shipped', 'cancelled'])

    def high_priority(self):
        """Новые заказы, которые висят более 24 часов"""
        day_ago = timezone.now() - timedelta(days=1)
        return self.filter(status='new', order_date__lt=day_ago)    

class Order(models.Model):
    # Варианты статусов
    STATUS_CHOICES = [
        ('new', 'Новый'),
        ('paid', 'Оплачен'),
        ('shipped', 'Доставлен'),
        ('cancelled', 'Отменен'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    products = models.ManyToManyField(Product, verbose_name="Товары в заказе")
    order_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Последнее изменение")
    total_sum = models.DecimalField(max_digits=10, decimal_places=2)
    
    # ДОБАВЛЯЕМ ЭТО ПОЛЕ:
    status = models.CharField(
        max_length=10, 
        choices=STATUS_CHOICES, 
        default='new', 
        verbose_name="Статус заказа"
    )
    def __str__(self):
        # Теперь вместо "Order object (4)" будет: "Заказ №4 (Иван)"
        # Локальное время форматируем для красоты
        date_str = self.order_date.strftime('%d.%m.%Y') if self.order_date else "Новый"
        return f"Заказ №{self.id} — {self.user.username} ({date_str})"

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        # Сортировка по дате: знак '-' означает обратный порядок (сначала новые)
        ordering = ['-order_date']

class Profile(models.Model):
    # null=True позволяет иметь профиль без аккаунта (для гостевых заказов)
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Аккаунт")
    
    # Поля, которые заполняют и гости, и профи
    full_name = models.CharField(max_length=255, verbose_name="ФИО")
    phone = models.CharField(max_length=20, verbose_name="Телефон")
    email = models.EmailField(verbose_name="Email")

    class Meta:
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили"

    def __str__(self):
        return self.full_name or "Анонимный клиент"

# Автоматическое создание профиля при регистрации юзера
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance, full_name=instance.get_full_name(), email=instance.email)    


@receiver(m2m_changed, sender=Order.products.through)
def reduce_glaze_stock(sender, instance, action, **kwargs):
    if action == "post_add":
        for product in instance.products.all():
            for glaze in product.glazes.all():
                # Оберните 0.05 в Decimal()
                glaze.stock_weight -= Decimal('0.05') 
                glaze.save()