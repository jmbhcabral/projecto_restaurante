
from .admin_loyalty import *  # noqa
from django.contrib import admin

from djangoapp.fidelidade.models.legacy_models import (
    ComprasFidelidade,
    Fidelidade,
    OfertasFidelidade,
    Perguntas,
    ProdutoFidelidadeIndividual,
    RespostaFidelidade,
    Respostas,
)
from djangoapp.fidelidade.models.fidelidade_audit_read import FidelidadeAuditRead
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.fidelidade.models.notificacao_automatica import NotificacaoAutomatica


@admin.register(Fidelidade)
class FidelidadeAdmin(admin.ModelAdmin):
    list_display = ('id', 'nome', 'desconto', 'ementa')
    search_fields = ('id', 'nome', 'desconto', 'ementa__nome')
    list_filter = ('id', 'nome', 'desconto', 'ementa__nome')
    ordering = ('id', 'nome', 'desconto', 'ementa__nome')


@admin.register(ProdutoFidelidadeIndividual)
class ProdutoFidelidadeIndividualAdmin(admin.ModelAdmin):
    list_display = ('id', 'produto', 'fidelidade',
                    'pontos_recompensa', 'pontos_para_oferta')
    search_fields = ('id', 'produto__nome', 'fidelidade__nome',
                     'pontos_recompensa', 'pontos_para_oferta')
    list_filter = ('id', 'produto__nome', 'fidelidade__nome',
                   'pontos_recompensa', 'pontos_para_oferta')
    ordering = ('id', 'produto__nome', 'fidelidade__nome',
                'pontos_recompensa', 'pontos_para_oferta')


@admin.register(ComprasFidelidade)
class ComprasFidelidadeAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'fidelidade', 'utilizador', 'compra', 'pontos_adicionados',
        'criado_em', 'chave_g', 'expirado'
    )
    search_fields = ('id', 'fidelidade__nome', 'utilizador__username',
                     'compra', 'pontos_adicionados', 'criado_em', 'chave_g',
                     'expirado'
                     )
    list_filter = ('id', 'fidelidade__nome', 'utilizador__username', 'compra',
                   'pontos_adicionados', 'criado_em', 'chave_g',
                   'expirado'
                   )
    ordering = ('id', 'fidelidade__nome', 'utilizador__username', 'compra',
                'pontos_adicionados', 'criado_em', 'chave_g', 'expirado'

                )
    list_editable = ('expirado',)


@admin.register(OfertasFidelidade)
class OfertasFidelidadeAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'fidelidade', 'utilizador', 'pontos_gastos', 'criado_em',
        'processado'
    )
    search_fields = ('id', 'fidelidade__nome',
                     'utilizador__username', 'pontos_gastos', 'criado_em',
                     'processado'
                     )
    list_filter = ('id', 'fidelidade__nome',
                   'utilizador__username', 'pontos_gastos', 'criado_em',
                   'processado'
                   )
    ordering = ('id', 'fidelidade__nome',
                'utilizador__username', 'pontos_gastos', 'criado_em',
                'processado'
                )
    list_editable = ('processado',)


@admin.register(MovimentoPontos)
class MovimentoPontosAdmin(admin.ModelAdmin):
    list_display = ('id', 'utilizador', 'fidelidade', 'tipo', 'status', 'pontos', 'source', 'executed_by', 'is_legacy', 'criado_em')
    search_fields = ('id', 'utilizador__username', 'fidelidade__nome', 'tipo', 'status', 'pontos', 'source', 'executed_by', 'is_legacy', 'criado_em')
    list_filter = ('id', 'utilizador__username', 'fidelidade__nome', 'tipo', 'status', 'pontos', 'source', 'executed_by', 'is_legacy', 'criado_em')
    ordering = ('id', 'utilizador__username', 'fidelidade__nome', 'tipo', 'status', 'pontos', 'source', 'executed_by', 'is_legacy', 'criado_em')


@admin.register(FidelidadeAuditRead)
class FidelidadeAuditReadAdmin(admin.ModelAdmin):
    list_display = ('id', 'actor', 'target_user', 'action', 'ip', 'user_agent', 'query', 'created_at')
    search_fields = ('id', 'actor__username', 'target_user__username', 'action', 'ip', 'user_agent', 'query', 'created_at')
    list_filter = ('id', 'actor__username', 'target_user__username', 'action', 'ip', 'user_agent', 'query', 'created_at')
    ordering = ('id', 'actor__username', 'target_user__username', 'action', 'ip', 'user_agent', 'query', 'created_at')

@admin.register(Perguntas)
class PerguntasAdmin(admin.ModelAdmin):
    list_display = ('id', 'pergunta')
    search_fields = ('id', 'pergunta')
    list_filter = ('id', 'pergunta')
    ordering = ('id', 'pergunta')


@admin.register(Respostas)
class RespostasAdmin(admin.ModelAdmin):
    list_display = ('id', 'pergunta', 'resposta')
    search_fields = ('id', 'pergunta__pergunta', 'resposta')
    list_filter = ('id', 'pergunta__pergunta', 'resposta')
    ordering = ('id', 'pergunta__pergunta', 'resposta')


@admin.register(RespostaFidelidade)
class RespostaFidelidadeAdmin(admin.ModelAdmin):
    list_display = ('id', 'resposta', 'tipo_fidelidade')
    search_fields = ('id', 'resposta__resposta', 'tipo_fidelidade__nome')
    list_filter = ('id', 'resposta__resposta', 'tipo_fidelidade__nome')
    ordering = ('id', 'resposta__resposta', 'tipo_fidelidade__nome')


@admin.register(NotificacaoAutomatica)
class NotificacaoAutomaticaAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'tipo', 'referencia_data', 'enviado_em')
    search_fields = ('id', 'user__username', 'tipo', 'referencia_data', 'enviado_em')
    list_filter = ('id', 'user__username', 'tipo', 'referencia_data', 'enviado_em')
    ordering = ('id', 'user__username', 'tipo', 'referencia_data', 'enviado_em')