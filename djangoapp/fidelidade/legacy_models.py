''' Este ficheiro contém os modelos de dados da aplicação fidelidade '''

from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q
from django.utils import timezone

from djangoapp.restau.models import Ementa, Products
from djangoapp.utils.model_validators import calcular_pontos


class Fidelidade(models.Model):
    class Meta:
        verbose_name = 'Fidelidade'
        verbose_name_plural = 'Fidelidades'

    nome = models.CharField(max_length=200, verbose_name='Nome')
    desconto = models.IntegerField(
        null=False, blank=False, verbose_name='Desconto')
    ementa = models.ForeignKey(
        Ementa,
        on_delete=models.CASCADE,
        default=None,
    )

    def __str__(self):
        return self.nome


class ProdutoFidelidadeIndividual(models.Model):
    class Meta:
        verbose_name = 'Produto Fidelidade Individual'
        verbose_name_plural = 'Produtos Fidelidade Individual'

    fidelidade = models.ForeignKey(Fidelidade, on_delete=models.CASCADE)
    produto = models.ForeignKey(
        Products,
        on_delete=models.CASCADE,
        verbose_name='Produto',
    )

    pontos_recompensa = models.IntegerField(
        null=False, blank=False,
        verbose_name='Pontos Recompensa',
    )
    pontos_para_oferta = models.IntegerField(
        null=False, blank=False,
        verbose_name='Pontos para Oferta',
    )
    visibilidade = models.BooleanField(
        verbose_name='Visibilidade',
        default=False,
    )

    def save(self, *args, **kwargs):

        self.pontos_recompensa, self.pontos_para_oferta = calcular_pontos(
            self.produto, self.fidelidade)

        super().save(*args, **kwargs)

    def __str__(self):
        return f" {self.fidelidade} "


class ComprasFidelidade(models.Model):
    class Meta:
        verbose_name = 'Compra Fidelidade'
        verbose_name_plural = 'Compras Fidelidade'

    fidelidade = models.ForeignKey(
        Fidelidade,
        on_delete=models.CASCADE)

    utilizador = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=False,
        blank=False,
        default=None,
    )

    compra = models.DecimalField(
        max_digits=10, decimal_places=3, null=False, blank=False,
        verbose_name='Compra',
    )

    pontos_adicionados = models.DecimalField(
        max_digits=10, decimal_places=3, null=False, blank=False,
        verbose_name='Pontos Adicionados',
    )

    criado_em = models.DateTimeField(
        default=timezone.now,
        verbose_name='Criado em',)

    chave_g = models.CharField(
        max_length=200,
        unique=True,
        null=True,
        blank=True,
        verbose_name='Chave G',
    )

    expirado = models.BooleanField(
        verbose_name='Expirado',
        default=False,
    )

    def __str__(self):
        return f" {self.fidelidade} - {self.utilizador} "


class OfertasFidelidade(models.Model):
    class Meta:
        verbose_name = 'Oferta Fidelidade'
        verbose_name_plural = 'Ofertas Fidelidade'

    fidelidade = models.ForeignKey(
        Fidelidade,
        on_delete=models.CASCADE)

    utilizador = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=False,
        blank=False,
        default=None,
    )

    pontos_gastos = models.DecimalField(
        max_digits=10, decimal_places=2, null=False, blank=False,
        verbose_name='Pontos Gastos',
    )
    processado = models.BooleanField(
        verbose_name='Processado',
        default=False,
    )

    criado_em = models.DateTimeField(
        default=timezone.now,
        verbose_name='Criado em',
    )

    def __str__(self):
        return f" {self.fidelidade} - {self.utilizador} "
    

class MovimentoPontos(models.Model):
    class Tipo(models.TextChoices):
        CREDITO = "CREDITO", "Crédito"
        DEBITO_RES = "DEBITO_RES", "Resgate"
        DEBITO_EXP = "DEBITO_EXP", "Expiração"
        AJUSTE = "AJUSTE", "Ajuste"

    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        CONFIRMADO = "CONFIRMADO", "Confirmado"
        CANCELADO = "CANCELADO", "Cancelado"

    class Source(models.TextChoices):
        STAFF = "STAFF", "Staff"
        SYSTEM = "SYSTEM", "System"
        USER = "USER", "User"
        ADMIN = "ADMIN", "Admin"

    utilizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="movimentos_pontos",
    )

    fidelidade = models.ForeignKey(
        "Fidelidade",
        on_delete=models.CASCADE,
        related_name="movimentos_pontos",
    )

    tipo = models.CharField(max_length=20, choices=Tipo.choices)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CONFIRMADO,
    )

    # Legacy points (will be deprecated after migration)
    pontos = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)

    # New points source of truth: integer milli-points (3 decimal places)
    pontos_milli = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Pontos em milli-unidades. Ex: 1.234 pontos => 1234.",
    )

    purchase_total_cents = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Snapshot do valor total da compra (em cêntimos).",
    )
    purchase_currency = models.CharField(
        max_length=3,
        default="EUR",
        help_text="Moeda do snapshot (ISO 4217).",
    )

    compra = models.ForeignKey(
        "ComprasFidelidade",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="movimentos_pontos",
    )

    oferta = models.ForeignKey(
        "OfertasFidelidade",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="movimentos_pontos",
    )

    code = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Código lógico do evento (ex: PROFILE_COMPLETED_BONUS)",
    )

    # Audit fields
    executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimentos_pontos_executados",
        editable=False,
    )

    is_legacy = models.BooleanField(default=False, editable=False)

    source = models.CharField(
        max_length=10,
        choices=Source.choices,
        default=Source.SYSTEM,
        editable=False,
        db_index=True,
    )

    criado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Movimento de Pontos"
        verbose_name_plural = "Movimentos de Pontos"
        indexes = [
            models.Index(fields=["utilizador", "fidelidade", "status"]),
            models.Index(fields=["utilizador", "criado_em"]),
            models.Index(fields=["tipo"]),
            models.Index(fields=["executed_by", "criado_em"]),
            models.Index(fields=["utilizador", "status", "criado_em"]),
        ]
        constraints = [
            # NOTE: avoid treating "" as a valid code (empty string is not null)
            models.UniqueConstraint(
                fields=["utilizador", "fidelidade", "code"],
                condition=Q(code__isnull=False) & ~Q(code=""),
                name="uniq_user_fidelity_event_code_not_empty",
            ),
            models.CheckConstraint(
                check=(
                    Q(is_legacy=True)
                    | Q(source__in=["SYSTEM", "USER"])
                    | Q(executed_by__isnull=False)
                ),
                name="mov_pontos_executed_by_required_for_staff_admin",
            ),
        ]

    @staticmethod
    def decimal_points_to_milli(value: Decimal) -> int:
        # Convert Decimal points (3dp) -> milli integer safely.
        d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        return int(d * 1000)

    def get_pontos_milli(self) -> int:
        # Unified getter for points in milli-units, with legacy fallback.
        if self.pontos_milli is not None:
            return int(self.pontos_milli)
        if self.pontos is None:
            return 0
        return self.decimal_points_to_milli(self.pontos)

    def save(self, *args, **kwargs):
        # Prevent changing executed_by after creation (immutability)
        if self.pk:
            old = type(self).objects.only("executed_by_id").get(pk=self.pk)
            if old.executed_by_id != self.executed_by_id:
                raise ValueError("executed_by is immutable once set.")
        super().save(*args, **kwargs)

    def __str__(self):
        # Show points in a human-friendly way (3 decimals) without floats.
        milli = self.get_pontos_milli()
        # e.g. 1234 -> "1.234"
        inteiro = milli // 1000
        frac = abs(milli % 1000)
        return f"{self.utilizador} - {self.tipo} - {inteiro}.{frac:03d}"


class Perguntas(models.Model):
    class Meta:
        verbose_name = 'Pergunta'
        verbose_name_plural = 'Perguntas'

    code = models.SlugField(max_length=50, unique=True, help_text='Código único para a pergunta')
    pergunta = models.CharField(max_length=200, verbose_name='Pergunta')

    def __str__(self):
        return self.pergunta


class Respostas(models.Model):
    class Meta:
        verbose_name = 'Resposta'
        verbose_name_plural = 'Respostas'

    pergunta = models.ForeignKey(
        Perguntas,
        on_delete=models.CASCADE,
        verbose_name='Pergunta',
    )

    resposta = models.CharField(max_length=200, verbose_name='Resposta')

    value = models.SlugField(max_length=50, help_text='Código único para a resposta')

    def __str__(self):
        return self.resposta


class RespostaFidelidade(models.Model):
    class Meta:
        verbose_name = 'Resposta Fidelidade'
        verbose_name_plural = 'Respostas Fidelidade'

    resposta = models.ForeignKey(
        Respostas,
        on_delete=models.CASCADE,
        verbose_name='Resposta',
    )

    tipo_fidelidade = models.ForeignKey(
        Fidelidade,
        on_delete=models.CASCADE,
        verbose_name='Tipo Fidelidade',
    )

    def __str__(self):
        return f"{self.resposta}"


class NotificacaoAutomatica(models.Model):
    TIPO_CHOICES = [
        ('birthday_minus_8', 'Aniversário -8 dias'),
        ('birthday_day', 'Aniversário - dia'),
        ('points_minus_15', 'Pontos -15 dias'),
        ('points_minus_7', 'Pontos -7 dia'),
        ('points_minus_1', 'Pontos -1 dia'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE)
    
    tipo = models.CharField(
        max_length=50,
        choices=TIPO_CHOICES,
    )

    referencia_data = models.DateField()
    enviado_em = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        unique_together = ('user', 'tipo', 'referencia_data')
        # garante que não mandas 2x a mesma notificação para o mesmo user / mesmo evento


class FidelidadeAuditRead(models.Model):
    class Action(models.TextChoices):
        STAFF_MOVEMENTS_VIEW = "STAFF_MOVEMENTS_VIEW", "Staff movements view"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fidelidade_audit_reads",
    )

    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fidelidade_audit_read_targets",
    )

    action = models.CharField(max_length=50, choices=Action.choices)
    created_at = models.DateTimeField(default=timezone.now)

    # Optional metadata
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, null=True, blank=True)
    query = models.JSONField(default=dict, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["target_user", "created_at"]),
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.action} actor={self.actor_id} target={self.target_user_id}"