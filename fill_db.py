import os
import sys
import django
import random
from decimal import Decimal

# Настройка путей
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings') # Убедитесь, что тут core.settings
django.setup()

from store.models import Category, Product, Glaze, Staff # Замените store на ваше имя приложения
from django.contrib.auth.models import User

def populate():
    print("=== Запуск наполнения БД ===")

    # 1. Мастера (проверьте, что в Staff поле называется 'name')
    masters_names = ['Елена Вернер', 'Игорь Гончар', 'Анна Керам']
    for m_name in masters_names:
        Staff.objects.get_or_create(name=m_name)

    # 2. Категории
    cats_names = ['Вазы', 'Тарелки', 'Кружки', 'Скульптуры', 'Чайники']
    cat_objs = [Category.objects.get_or_create(name=n)[0] for n in cats_names]

    # 3. ГЛАЗУРИ (50 штук)
    # Учитываем поля: color_name, stock_weight, price_per_kg, manufacturer
    adj = ['Звездный', 'Лесной', 'Вулканический', 'Дымчатый', 'Золотистый', 'Матовый', 'Глянцевый']
    col = ['нефрит', 'сапфир', 'рубин', 'мрамор', 'цитрин', 'кобальт', 'антрацит']
    mans = ['КерамТех', 'GlobalGlaze', 'Мастерская Глины', 'ЦветМир']

    for _ in range(50):
        g_name = f"{random.choice(adj)} {random.choice(col)} {random.randint(1, 1000)}"
        Glaze.objects.get_or_create(
            color_name=g_name, 
            defaults={
                'price_per_kg': Decimal(random.randint(500, 2500)),
                'stock_weight': Decimal(random.uniform(1.0, 15.0)), # Обязательное поле!
                'manufacturer': random.choice(mans)
            }
        )

    all_glazes = list(Glaze.objects.all())
    print(f"Глазури в базе: {len(all_glazes)}")

    # 4. ТОВАРЫ (100 штук)
    for i in range(1, 101):
        product = Product.objects.create(
            name=f"Изделие #{i}",
            price=Decimal(random.randint(1200, 8000)),
            stock_qty=random.randint(1, 20),
            category=random.choice(cat_objs)
        )
        # Привязываем 1-3 случайные глазури
        selected_glazes = random.sample(all_glazes, k=random.randint(1, 3))
        product.glazes.add(*selected_glazes)

    print("=== Заполнение завершено! Создано 100 товаров, 50 глазурей и 3 мастера. ===")

if __name__ == '__main__':
    populate()