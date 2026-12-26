from drf_spectacular.utils import extend_schema_view
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsWaiter, IsChef
from config.schema import operation

from .serializers import OrderSerializer
from .workflow_services import TRANSITION_RULES, transition_order


def workflow_schema(action, summary):
    rule = TRANSITION_RULES[action]
    role = "Assigned WAITER" if rule["role"] == "WAITER" else rule["role"]
    return extend_schema_view(
        patch=operation(
            "Order workflow", summary, role, {200: OrderSerializer},
            description=f"Active session required. Move from {' or '.join(rule['from'])} to {rule['to']}.",
            errors=(404, 409),
        )
    )


class OrderTransitionView(APIView):

    action = None

    def patch(self, request, pk):

        order = transition_order(
            user=request.user,
            order_id=pk,
            action=self.action,
        )

        return Response(OrderSerializer(order).data)


@workflow_schema("queue", "Queue an order with no pending proposals")
class QueueOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "queue"


@workflow_schema("start-prep", "Start preparation and calculate the ETA")
class StartPrepView(OrderTransitionView):

    permission_classes = [IsChef]
    action = "start-prep"


@workflow_schema("mark-ready", "Mark an order ready")
class MarkReadyView(OrderTransitionView):

    permission_classes = [IsChef]
    action = "mark-ready"


@workflow_schema("serve", "Mark an order served")
class ServeOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "serve"


@workflow_schema("cancel", "Cancel an order and reject pending changes")
class CancelOrderView(OrderTransitionView):

    permission_classes = [IsWaiter]
    action = "cancel"
