"""What each page does."""

import requests
from django.http import Http404, JsonResponse
from django.views import View

from shop.models import Order


class OrderList(View):
    def get(self, request):
        return JsonResponse({"orders": list(Order.objects.values("id", "status"))})


def pay(request, number):
    if not Order.objects.filter(id=number).exists():
        raise Http404
    answer = requests.post(f"http://api/api/orders/{number}/pay", timeout=5)
    return JsonResponse(answer.json(), status=answer.status_code)


def wait_until_paid(number):
    while True:  # WH001
        requests.get(f"http://api/api/orders/{number}", timeout=5)
