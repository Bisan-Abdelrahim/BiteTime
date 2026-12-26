from drf_spectacular.utils import extend_schema_view
from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsWaiter
from config.schema import operation

from .models import WaiterCall, TableSession
from .serializers import WaiterCallSerializer
from .waiter_call_services import resolve_waiter_call


@extend_schema_view(
    get=operation(
        "Waiter calls", "List pending calls", "WAITER", {200: WaiterCallSerializer(many=True)},
        description="Calls for your active sessions, oldest first.",
    ),
)
class WaiterCallListView(generics.ListAPIView):

    serializer_class = WaiterCallSerializer
    permission_classes = [IsWaiter]

    def get_queryset(self):

        return (
            WaiterCall.objects.filter(
                table_session__assigned_waiter=self.request.user,
                table_session__status=TableSession.Status.ACTIVE,
                status=WaiterCall.Status.PENDING,
            )
            .select_related("table_session__table")
            .order_by("created_at")
        )


@extend_schema_view(
    patch=operation(
        "Waiter calls", "Resolve a call", "Assigned WAITER", {200: WaiterCallSerializer},
        description="Returns the resolved call for an active session, including on repeat requests.",
        errors=(404,),
    ),
)
class WaiterCallResolveView(APIView):

    permission_classes = [IsWaiter]

    def patch(self, request, pk):

        waiter_call = resolve_waiter_call(
            waiter=request.user,
            call_id=pk,
        )

        return Response(
            WaiterCallSerializer(waiter_call).data
        )
