# djangoapp/fidelidade/models/movimento_pontos.py
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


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

    # --- NEW: audit of applied rules/policy ---
    applied_policy = models.ForeignKey(
        "LoyaltyPolicy",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="movimentos_pontos",
        help_text="Policy applied when this movement was created (audit/debug).",
    )

    was_fallback = models.BooleanField(
        default=False,
        help_text="True if fallback policy was applied (outside window/rules).",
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
            models.UniqueConstraint(
                fields=["utilizador", "fidelidade", "code"],
                condition=Q(code__isnull=False) & ~Q(code=""),
                name="uniq_user_fidelity_event_code_not_empty",
            ),
            # QR purchase codes represent a physical receipt and must be globally
            # unique — no two users can redeem the same QR code.
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(code__startswith="PURCHASE:QR:"),
                name="uniq_purchase_qr_code_global",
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
        # English comment: Convert Decimal points (3dp) -> milli integer safely.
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
        # English comment: Prevent changing executed_by after creation (immutability)
        if self.pk:
            old = type(self).objects.only("executed_by_id").get(pk=self.pk)
            if old.executed_by_id != self.executed_by_id:
                raise ValueError("executed_by is immutable once set.")
        super().save(*args, **kwargs)

    def __str__(self):
        # English comment: Show points in a human-friendly way (3 decimals) without floats.
        milli = self.get_pontos_milli()
        inteiro = milli // 1000
        frac = abs(milli % 1000)
        return f"{self.utilizador} - {self.tipo} - {inteiro}.{frac:03d}"