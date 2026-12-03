"""Load the demo catalogue from seed/catalogue.json (repository root).

Usage (from OnlineShop/):  python configdrf/seed_data.py
Safe to run many times: existing products are updated, stock is never changed.
"""
import json
import os
from pathlib import Path

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'configdrf.settings')
django.setup()

from django.utils.text import slugify  # noqa: E402
from core.models import Category, Product  # noqa: E402

SEED_FILE = Path(__file__).resolve().parents[2] / 'seed' / 'catalogue.json'


def load_seed_file(path=SEED_FILE):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def seed_categories_and_products(data=None):
    data = data or load_seed_file()
    created_categories = {}
    for item in data['categories']:
        name, description = item['name'], item['description']
        category, _ = Category.objects.get_or_create(
            name=name,
            defaults={'description': description, 'is_active': True},
        )
        if category.description != description or not category.is_active:
            category.description = description
            category.is_active = True
            category.save(update_fields=('description', 'is_active'))
        created_categories[name] = category

    for item in data['products']:
        name = item['name']
        category = created_categories[item['category']]
        sku = f"SHOP-{slugify(name).replace('-', '').upper()[:24]}"
        product, created = Product.objects.get_or_create(
            name=name,
            defaults={
                'sku': sku,
                'price': item['price'],
                'description': item['description'],
                'stock_qty': item['stock_qty'],
                'category': category,
                'image_url': item['image_url'],
            },
        )
        if not created:
            product.sku = sku
            product.price = item['price']
            product.description = item['description']
            product.category = category
            product.image_url = item['image_url']
            product.save(update_fields=('sku', 'price', 'description', 'category', 'image_url'))
    print(f"Synchronized {len(data['products'])} products from {SEED_FILE.name} without changing stock.")


def seed():
    seed_categories_and_products()


if __name__ == '__main__':
    seed()
