import os
import django

# Настройка окружения Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from store.models import Category, Glaze, Product, Staff

def seed_db():
    print("Начинаю заполнение базы данных...")

    # 1. Создаем категории
    cat_cups, _ = Category.objects.get_or_create(name="Кружки")
    cat_plates, _ = Category.objects.get_or_create(name="Тарелки")

    # 2. Создаем глазури
    g1, _ = Glaze.objects.get_or_create(color_name="Морская волна", stock_weight=5.5, manufacturer="Botz")
    g2, _ = Glaze.objects.get_or_create(color_name="Белый глянец", stock_weight=10.0, manufacturer="Terracolor")

    # 3. Создаем мастеров
    s1, _ = Staff.objects.get_or_create(name="Иван Гончар", specialty="Гончарный круг")

    # 4. Создаем товары и привязываем Many-to-Many
    p1, created = Product.objects.get_or_create(
        name="Кружка 'Океан'", 
        price=1200, 
        stock_qty=15, 
        category=cat_cups
    )
    if created:
        p1.glazes.add(g1, g2) # Добавляем сразу две глазури

    print("Готово! База данных заполнена тестовыми данными.")

if __name__ == '__main__':
    seed_db()