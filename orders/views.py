from django.contrib.auth import get_user_model, authenticate
from django.core.mail import send_mail
from django.db import transaction
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (Shop, Category, Product, ProductInfo,
                     Contact, Order, OrderItem)
from .serializers import (RegisterSerializer, ShopSerializer,
                          CategorySerializer, ProductSerializer,
                          ContactSerializer, OrderSerializer,
                          OrderItemSerializer)

User = get_user_model()


class RegisterView(APIView):
    """Регистрация. Создаёт неактивного пользователя и шлёт письмо."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        send_mail(
            'Подтверждение регистрации',
            'Аккаунт создан. Активируйте его через администратора.',
            'noreply@shop.local', [user.email], fail_silently=True,
        )
        return Response({'status': 'ok'}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """Логин по email+password, возвращает JWT-пару."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        user = authenticate(request, username=email, password=password)
        if not user:
            return Response({'error': 'Invalid credentials'},
                            status=status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        return Response({'refresh': str(refresh),
                         'access': str(refresh.access_token)})


class ShopViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Shop.objects.all()
    serializer_class = ShopSerializer
    permission_classes = [permissions.AllowAny]


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.filter(is_active=True).select_related(
        'category', 'shop').prefetch_related('parameters', 'info')
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['category', 'shop']
    search_fields = ['name']


class ContactViewSet(viewsets.ModelViewSet):
    """CRUD адресов доставки текущего пользователя."""
    serializer_class = ContactSerializer

    def get_queryset(self):
        return Contact.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class BasketViewSet(viewsets.ViewSet):
    """Корзина = Order со статусом basket."""

    def _get_basket(self, user):
        order, _ = Order.objects.get_or_create(user=user, state='basket')
        return order

    @action(detail=False, methods=['get'])
    def list_items(self, request):
        order = self._get_basket(request.user)
        return Response(OrderSerializer(order).data)

    @action(detail=False, methods=['post'])
    def add(self, request):
        order = self._get_basket(request.user)
        serializer = OrderItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        p_info = serializer.validated_data['product_info']
        qty = serializer.validated_data['quantity']
        item, created = OrderItem.objects.get_or_create(
            order=order, product_info=p_info,
            defaults={'quantity': qty, 'price': p_info.price})
        if not created:
            item.quantity += qty
            item.save()
        return Response({'status': 'added'})

    @action(detail=False, methods=['post'])
    def remove(self, request):
        order = self._get_basket(request.user)
        item_id = request.data.get('item_id')
        OrderItem.objects.filter(order=order, id=item_id).delete()
        return Response({'status': 'removed'})

    @action(detail=False, methods=['post'])
    def confirm(self, request):
        order = self._get_basket(request.user)
        contact_id = request.data.get('contact_id')
        contact = Contact.objects.filter(user=request.user, id=contact_id).first()
        if not contact:
            return Response({'error': 'Contact not found'},
                            status=status.HTTP_400_BAD_REQUEST)
        if not order.items.exists():
            return Response({'error': 'Basket is empty'},
                            status=status.HTTP_400_BAD_REQUEST)
        for item in order.items.select_related('product_info'):
            if item.quantity > item.product_info.quantity:
                return Response(
                    {'error': f'Недостаточно {item.product_info.product.name}'},
                    status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            order.state = 'new'
            order.contact = contact
            order.save()
            for item in order.items.select_related('product_info'):
                pi = item.product_info
                pi.quantity -= item.quantity
                pi.save()
                pi.product.quantity = pi.quantity
                pi.product.save()

        send_mail(
            'Заказ оформлен',
            f'Ваш заказ №{order.id} принят.',
            'noreply@shop.local', [request.user.email], fail_silently=True,
        )
        return Response({'status': 'confirmed', 'order_id': order.id})


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """Список и детали заказов пользователя."""
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).exclude(
            state='basket').prefetch_related('items__product_info__product')

    @action(detail=True, methods=['patch'])
    def update_state(self, request, pk=None):
        order = self.get_object()
        new_state = request.data.get('state')
        if new_state not in dict(Order.STATUS_CHOICES):
            return Response({'error': 'Invalid state'},
                            status=status.HTTP_400_BAD_REQUEST)
        order.state = new_state
        order.save()
        send_mail(
            'Статус заказа обновлён',
            f'Заказ №{order.id}: {new_state}',
            'noreply@shop.local', [order.user.email], fail_silently=True,
        )
        return Response(OrderSerializer(order).data)


class PartnerOrdersView(APIView):
    """Поставщик видит заказы, где есть его товары."""
    def get(self, request):
        items = OrderItem.objects.filter(
            product_info__shop__state=True
        ).exclude(order__state='basket').select_related(
            'order', 'product_info__product', 'product_info__shop')
        data = [
            {
                'order_id': i.order.id,
                'order_state': i.order.state,
                'product': i.product_info.product.name,
                'quantity': i.quantity,
                'price': str(i.price),
            }
            for i in items
        ]
        return Response(data)