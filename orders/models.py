from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=False)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.email


class Shop(models.Model):
    name = models.CharField(max_length=100)
    url = models.URLField(blank=True, null=True)
    filename = models.CharField(max_length=100, blank=True)
    state = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=100)
    shops = models.ManyToManyField(Shop, related_name='categories', blank=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, related_name='products',
                                 on_delete=models.CASCADE)
    shop = models.ForeignKey(Shop, related_name='products',
                             on_delete=models.CASCADE)
    description = models.TextField(blank=True)
    quantity = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    article = models.CharField(max_length=50, unique=True)
    external_id = models.PositiveIntegerField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.shop.name})'


class ProductParameter(models.Model):
    product = models.ForeignKey(Product, related_name='parameters',
                                on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    value = models.CharField(max_length=200)

    def __str__(self):
        return f'{self.name}: {self.value}'


class ProductInfo(models.Model):
    product = models.ForeignKey(Product, related_name='info',
                                on_delete=models.CASCADE)
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    article = models.CharField(max_length=50)

    class Meta:
        unique_together = ('product', 'shop', 'article')

    def __str__(self):
        return f'{self.product.name} @ {self.shop.name}'


class Contact(models.Model):
    user = models.ForeignKey(User, related_name='contacts',
                             on_delete=models.CASCADE)
    city = models.CharField(max_length=50)
    street = models.CharField(max_length=100)
    house = models.CharField(max_length=20)
    apartment = models.CharField(max_length=20, blank=True)
    phone = models.CharField(max_length=20)

    def __str__(self):
        return f'{self.city}, {self.street} {self.house}'


class Order(models.Model):
    STATUS_CHOICES = [
        ('basket', 'Корзина'),
        ('new', 'Новый'),
        ('confirmed', 'Подтверждён'),
        ('assembling', 'Собирается'),
        ('sent', 'Отправлен'),
        ('delivered', 'Доставлен'),
        ('canceled', 'Отменён'),
    ]
    user = models.ForeignKey(User, related_name='orders',
                             on_delete=models.CASCADE)
    dt = models.DateTimeField(auto_now_add=True)
    state = models.CharField(max_length=20, choices=STATUS_CHOICES, default='basket')
    contact = models.ForeignKey(Contact, null=True, blank=True,
                                on_delete=models.SET_NULL)

    def total_sum(self):
        return sum(i.quantity * i.price for i in self.items.all())

    def __str__(self):
        return f'Заказ #{self.id} ({self.state})'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items',
                              on_delete=models.CASCADE)
    product_info = models.ForeignKey(ProductInfo, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('order', 'product_info')
