import yaml
from django.core.management.base import BaseCommand
from orders.models import (Shop, Category, Product,
                           ProductInfo, ProductParameter)


class Command(BaseCommand):
    """Импорт товаров из YAML-файлов."""
    help = 'Import products from YAML files'

    def add_arguments(self, parser):
        parser.add_argument('files', nargs='+', type=str)

    def handle(self, *args, **options):
        for file_path in options['files']:
            self.import_file(file_path)

    def import_file(self, path):
        with open(path, encoding='utf-8') as f:
            data = yaml.safe_load(f)

        shop, _ = Shop.objects.get_or_create(
            name=data['shop'], defaults={'filename': path})
        shop.filename = path
        shop.save()

        # 1) Категории — могут быть списком {id, name}
        categories = {}
        for cat in data.get('categories', []):
            category, _ = Category.objects.get_or_create(
                id=cat['id'], defaults={'name': cat['name']})
            category.name = cat['name']
            category.save()
            category.shops.add(shop)
            categories[cat['id']] = category

        # 2) Товары: поддерживаем оба формата YAML —
        #    а) плоский список goods[] на верхнем уровне (как в задании)
        #    б) вложенные products[] внутри категорий (обратная совместимость)
        goods = data.get('goods')
        if goods is None:
            goods = []
            for cat in data.get('categories', []):
                for prod in cat.get('products', []):
                    prod = dict(prod)
                    prod.setdefault('category', cat['id'])
                    goods.append(prod)

        for prod in goods:
            cat_id = prod.get('category')
            category = categories.get(cat_id)
            if category is None and cat_id is not None:
                category, _ = Category.objects.get_or_create(
                    id=cat_id, defaults={'name': f'Category {cat_id}'})
                categories[cat_id] = category

            product, _ = Product.objects.update_or_create(
                article=str(prod['id']),
                defaults={
                    'name': prod['name'],
                    'category': category,
                    'external_id': prod['id'],
                },
            )
            ProductInfo.objects.update_or_create(
                product=product, shop=shop, article=str(prod['id']),
                defaults={'price': prod['price'],
                          'quantity': prod['quantity']},
            )
            product.parameters.all().delete()
            for p_name, p_value in prod.get('parameters', {}).items():
                ProductParameter.objects.create(
                    product=product, name=p_name, value=str(p_value))

        self.stdout.write(self.style.SUCCESS(f'Imported: {path}'))
