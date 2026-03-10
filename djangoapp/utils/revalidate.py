import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def revalidate_public_menu() -> None:
    """
    Chama o endpoint Next.js para invalidar o cache ISR do menu público.
    Deve ser chamada após qualquer alteração que afete o menu visível ao público.
    Falha silenciosa: erros são registados mas nunca propagados ao chamador.
    """
    secret: str = getattr(settings, "REVALIDATE_SECRET", "")
    base_url: str = getattr(settings, "NEXTJS_BASE_URL", "")

    if not secret or not base_url:
        logger.warning(
            "revalidate_public_menu: REVALIDATE_SECRET ou NEXTJS_BASE_URL não configurados."
        )
        return

    try:
        res = requests.post(
            f"{base_url}/api/revalidate/menu-public",
            headers={"x-revalidate-secret": secret},
            timeout=5,
        )
        res.raise_for_status()
        logger.info("revalidate_public_menu: cache Next.js invalidado com sucesso.")
    except Exception as exc:
        logger.error("revalidate_public_menu: falhou — %s", exc)
