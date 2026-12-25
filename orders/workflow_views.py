from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsWaiter, IsChef

from .serializers import OrderSerializer
from .workflow_services import transition_order


class OrderTransitionView(APIView):

    action = None

    def patch(self, request, pk):

        order = transition_order(
            user=request.user,
            order_id=pk,
            action=self.action,
        )

        return Response(OrderSerializer(order).data)


class QueueOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "queue"


class StartPrepView(OrderTransitionView):

    permission_classes = [IsChef]
    action = "start-prep"


class MarkReadyView(OrderTransitionView):

    permission_classes = [IsChef]
    action = "mark-ready"


class ServeOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "serve"


class CancelOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "cancel"