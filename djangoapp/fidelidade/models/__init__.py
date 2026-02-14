# djangoapp/fidelidade/models/__init__.py
# legacy models (existing)
from .legacy_models import (
    ComprasFidelidade,
    Fidelidade,
    OfertasFidelidade,
    Perguntas,
    ProdutoFidelidadeIndividual,
    RespostaFidelidade,
    Respostas,
)
from .loyalty import (
    LoyaltyPlan,
    LoyaltyPolicy,
    TimeWindow,
    TimeWindowRule,
    UserEntitlement,
)
from .movimento_pontos import (
    MovimentoPontos,
)
from .notificacao_automatica import NotificacaoAutomatica

__all__ = [
    "LoyaltyPolicy",
    "TimeWindow",
    "LoyaltyPlan",
    "UserEntitlement",
    "TimeWindowRule",
    "MovimentoPontos",
    "NotificacaoAutomatica",
    "FidelidadeAuditRead",
    # legacy
    "Fidelidade",
    "RespostaFidelidade",
    "ProdutoFidelidadeIndividual",
    "ComprasFidelidade",
    "OfertasFidelidade",
    "Perguntas",
    "Respostas",
]