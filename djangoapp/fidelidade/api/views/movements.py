# djangoapp/fidelidade/api/views/movements.py
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.movements import MovimentoPontosItemSerializer
from djangoapp.fidelidade.ledger import get_movimentos_pontos


class FidelidadeMeMovementsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # NOTE: For now we paginate in-memory. If list grows, move to DB pagination.
        movimentos = get_movimentos_pontos(user)

        page = int(request.query_params.get("page", "1"))
        page_size = int(request.query_params.get("page_size", "25"))
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)

        start = (page - 1) * page_size
        end = start + page_size

        items = movimentos[start:end]

        ser = MovimentoPontosItemSerializer(items, many=True)
        return Response(
            {
                "count": len(movimentos),
                "page": page,
                "page_size": page_size,
                "results": ser.data,
            }
        )