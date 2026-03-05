# ./djangoapp/commerce/management/commands/seed_commerce.py
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from djangoapp.commerce.models import (
    AddOnGroup,
    AddOnOption,
    Category,
    ComboChoiceGroup,
    ComboChoiceOption,
    Ingredient,
    MenuCategoryVisibility,
    MenuProductVisibility,
    MenuProfile,
    Product,
    ProductDefaultIngredient,
    ProductPrice,
)

# ----------------------------
# Helpers: EAN-13 generator
# ----------------------------

# English comment: Compute EAN-13 check digit from the first 12 digits.
def ean13_check_digit(base12: str) -> str:
    if len(base12) != 12 or not base12.isdigit():
        raise ValueError("base12 must be 12 digits")
    digits = [int(c) for c in base12]
    odd_sum = sum(digits[::2])
    even_sum = sum(digits[1::2])
    total = odd_sum + (even_sum * 3)
    return str((10 - (total % 10)) % 10)


# English comment: Deterministic EAN-13 from a prefix (<=12 digits) and a numeric body.
def make_ean13(prefix: str, body: str) -> str:
    base12 = (prefix + body)[:12].ljust(12, "0")
    return base12 + ean13_check_digit(base12)




# English comment: Allocates deterministic EAN-13 barcodes without collisions.
class BarcodeAllocator:
    def __init__(self, *, prefix: str = "560999", used: set[str] | None = None) -> None:
        self.prefix = prefix
        self.used = used or set()

    def allocate(self, sku: str) -> str:
        body_len = 12 - len(self.prefix)
        attempt = 0

        while True:
            seed = f"{sku}|{attempt}".encode("utf-8")
            h = hashlib.sha1(seed).hexdigest()

            # English comment: Use part of SHA1, map to numeric space and pad.
            num = int(h[:12], 16) % (10 ** body_len)
            body = str(num).zfill(body_len)

            code = make_ean13(self.prefix, body)

            if code not in self.used:
                self.used.add(code)
                return code

            attempt += 1


@dataclass(frozen=True)
class ProductSeed:
    sku: str
    name: str
    category_slug: str
    product_type: str  # "single" | "combo"

    description: str = ""

    adult_price: str | None = None
    kids_price: str | None = None


@dataclass(frozen=True)
class BurgerComposition:
    sku: str
    ingredients: list[str]


class Command(BaseCommand):
    help = "Seed commerce catalog (categories, ingredients, products, prices, combos, menu profiles)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Reset catalog + menu config (safe).")

    @transaction.atomic
    def handle(self, *args, **opts):
        reset = bool(opts["reset"])

        if reset:
            # English comment: Safe reset: catalog/menu only. Do NOT delete orders/carts.
            ComboChoiceOption.objects.all().delete()
            ComboChoiceGroup.objects.all().delete()
            AddOnOption.objects.all().delete()
            AddOnGroup.objects.all().delete()
            ProductDefaultIngredient.objects.all().delete()
            ProductPrice.objects.all().delete()
            Product.objects.all().delete()
            Ingredient.objects.all().delete()
            Category.objects.all().delete()
            MenuProfile.objects.all().delete()

        now = timezone.now()

        # English comment: Preload existing barcodes to avoid collisions when not using --reset.
        existing_used = set(
            Product.objects.exclude(barcode="").exclude(barcode__isnull=True).values_list("barcode", flat=True)
        )
        allocator = BarcodeAllocator(prefix="560999", used=existing_used)

        # ----------------------------
        # 1) Menu Profiles
        # ----------------------------
        for p in (
            {"name": "Default", "slug": "default", "is_active": True},
            {"name": "Student", "slug": "student", "is_active": True},
        ):
            MenuProfile.objects.update_or_create(
                slug=p["slug"],
                defaults={"name": p["name"], "is_active": p["is_active"]},
            )

        # ----------------------------
        # 2) Categories (with parent)
        # ----------------------------
        roots = [
            ("hamburgueres", "Hamburgueres"),
            ("acompanhamentos", "Acompanhamentos"),
            ("extras", "Extras"),
            ("bebidas", "Bebidas"),
            ("entradas", "Entradas"),
            ("sobremesas", "Sobremesas"),
            ("snacks", "Snacks"),
            ("vinhos", "Vinhos"),
            ("sangrias", "Sangrias"),
            ("sidras", "Sidras"),
            ("substituicoes", "Substituições"),
        ]

        cat_by_slug: dict[str, Category] = {}
        for slug, name in roots:
            obj, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={"name": name, "parent": None},
            )
            cat_by_slug[slug] = obj

        burgers_parent = cat_by_slug["hamburgueres"]
        burger_children = [
            ("hamburgueres-crianca", "Criança"),
            ("hamburgueres-soberbos", "Soberbos"),
            ("hamburgueres-momentos", "Momentos"),
            ("hamburgueres-vegetarianos", "Vegetarianos"),
        ]
        for slug, name in burger_children:
            obj, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={"name": name, "parent": burgers_parent},
            )
            cat_by_slug[slug] = obj

        # ----------------------------
        # 3) Products + Prices (adult/kids)
        # ----------------------------
        # English comment: Adult burgers list.
        adult_products: list[ProductSeed] = [
            # Criança
            ProductSeed("ADULT-BURGER-CHEESE", "Cheese", "hamburgueres-crianca", "single", "Pão, carne, cheddar, maionese e ketchup", adult_price="3.60"),
            ProductSeed("ADULT-BURGER-DOUBLE-CHEESE", "Double Cheeseburger", "hamburgueres-crianca", "single", "Pão, 2 carnes, 2 cheddar, maionese e ketchup", adult_price="5.70"),
            ProductSeed("ADULT-BURGER-TRIPLE-CHEESE", "Triple Cheeseburger", "hamburgueres-crianca", "single", "Pão, três carnes, três cheddar, maionese e ketchup", adult_price="7.80"),
            ProductSeed("ADULT-BURGER-CHICKEN", "Chicken", "hamburgueres-crianca", "single", "Pão, frango panado, alface e maionese", adult_price="5.70"),

            # Soberbos
            ProductSeed("ADULT-BURGER-DELIGHT", "Delight", "hamburgueres-soberbos", "single", "Pão grande, frango grelhado, alface e molho de alho", adult_price="7.80"),
            ProductSeed("ADULT-BURGER-TEXAS", "Texas", "hamburgueres-soberbos", "single", "Pão grande, carne grande, dois cheddar, dois aros de cebola e molho barbecue", adult_price="7.80"),
            ProductSeed("ADULT-BURGER-BIG-EXTREME", "Big Extreme", "hamburgueres-soberbos", "single", "Pão grande, carne grande, alface, tomate, cebola, flamengo e molho Big", adult_price="7.80"),
            ProductSeed("ADULT-BURGER-BIG-BACON-L", "Big Bacon L", "hamburgueres-soberbos", "single", "Pão grande, carne grande, cheddar, 3 tiras bacon, maionese e ketchup", adult_price="7.80"),
            ProductSeed("ADULT-BURGER-BIG-BACON-XL", "Big Bacon XL", "hamburgueres-soberbos", "single", "Pão grande, duas carnes grandes, dois cheddar, seis tiras bacon, maionese e ketchup", adult_price="9.65"),
            ProductSeed("ADULT-BURGER-BIG-BACON-XXL", "Big Bacon XXL", "hamburgueres-soberbos", "single", "Pão grande, três carnes grandes, três cheddar, nove tiras bacon, maionese e ketchup", adult_price="13.60"),

            # Momentos (parte 1)
            ProductSeed("ADULT-BURGER-COGUMELOS", "Cogumelos", "hamburgueres-momentos", "single", "Pão grande, carne plus e molho de natas com cogumelos", adult_price="9.65"),
            ProductSeed("ADULT-BURGER-BLACK", "Black", "hamburgueres-momentos", "single", "Pão preto, carne plus, rúcula, flamengo, cogumelos à bulhão pato e maionese", adult_price="9.65"),
            ProductSeed("ADULT-BURGER-HIPHOP", "HipHop", "hamburgueres-momentos", "single", "Pão grande, carne plus, cebola frita, tomate, ovo estrelado, bacon, cheddar, maionese e ketchup", adult_price="9.65"),
            ProductSeed("ADULT-BURGER-FUNK", "Funk", "hamburgueres-momentos", "single", "Pão grande, panado de frango, cebola frita, tomate, alface, cheddar, ovo estrelado, maionese e ketchup", adult_price="9.65"),
            ProductSeed("ADULT-BURGER-ROLOTE", "Rolote", "hamburgueres-momentos", "single", "Pão grande, carne plus, batata palha, alface, tomate, cebola na chapa, bacon, ovo estrelado, fiambre, queijo, maionese e ketchup", adult_price="10.15"),

            # Momentos (parte 2)
            ProductSeed("ADULT-BURGER-SWEET-HOT", "Sweet & Hot", "hamburgueres-momentos", "single", "Pão brioche, carne plus, geleia de ananás com pimenta, queijo emental e farofa de bacon. Picante", adult_price="10.15"),
            ProductSeed("ADULT-BURGER-BACON-JAM", "Bacon Jam", "hamburgueres-momentos", "single", "Pão brioche, carne plus, bacon jam, queijo emental, cebola roxa na chapa e molho com chilli. Picante", adult_price="10.15"),
            ProductSeed("ADULT-BURGER-HONEY-BRIE", "Honey Brie", "hamburgueres-momentos", "single", "Pão brioche, carne plus, rúcula, tomate, queijo brie, cebola roxa caramelizada no mel e bacon", adult_price="10.15"),
            ProductSeed("ADULT-BURGER-THAI", "Thai Burguer", "hamburgueres-momentos", "single", "Pão brioche, sweet chilli, carne plus, queijo raclete e salada de mamão com cenoura e amendoim. Picante", adult_price="10.15"),
            ProductSeed("ADULT-BURGER-CAPRESE", "Caprese", "hamburgueres-momentos", "single", "Pão brioche, carne plus, mozarela fresca, salada caprese com rúcula e pesto de manjericão", adult_price="10.15"),
            ProductSeed("ADULT-BURGER-CAMARAO", "Camarão", "hamburgueres-momentos", "single", "Pão, hambúrguer de camarão, rúcula, pepino e molho boom boom", adult_price="13.00"),

            # Vegetarianos
            ProductSeed("ADULT-BURGER-ESPINAFRE", "Espinafre", "hamburgueres-vegetarianos", "single", "Pão, panado de espinafres, alface, tomate e maionese", adult_price="6.60"),
            ProductSeed("ADULT-BURGER-LEGUMES", "Legumes", "hamburgueres-vegetarianos", "single", "Pão grande, panado de legumes, alface, tomate e maionese", adult_price="7.80"),

            # Acompanhamentos (adult)
            ProductSeed("ADULT-SIDE-BATATA-FRITA", "Batata frita", "acompanhamentos", "single", adult_price="2.20"),
            ProductSeed("ADULT-SIDE-BATATA-DOCE", "Batata doce frita", "acompanhamentos", "single", adult_price="3.50"),
            ProductSeed("ADULT-SIDE-SALADA", "Salada alface, tomate e cebola", "acompanhamentos", "single", adult_price="3.00"),

            # Extras (adult)
            ProductSeed("EXTRA-INGREDIENTE", "Ingrediente extra", "extras", "single", "Alface, tomate, cebola e cebola frita", adult_price="0.80"),
            ProductSeed("EXTRA-OVO-ESTRELADO", "Ovo estrelado", "extras", "single", adult_price="1.20"),
            ProductSeed("EXTRA-BACON", "Bacon", "extras", "single", adult_price="1.20"),
            ProductSeed("EXTRA-CEBOLA-CHAPA", "Cebola na chapa", "extras", "single", adult_price="1.20"),
            ProductSeed("EXTRA-MOLHOS-PRIME", "Molho Big, Alho e Barbecue", "extras", "single", adult_price="0.80"),
            ProductSeed("EXTRA-MOLHOS-SIMPLES", "Maionese, ketchup e Mostarda", "extras", "single", adult_price="0.30"),
            ProductSeed("EXTRA-CARNE-GRANDE", "Carne grande", "extras", "single", adult_price="2.50"),
            ProductSeed("EXTRA-CARNE-PLUS", "Carne plus", "extras", "single", adult_price="4.60"),

            # Refrigerantes (adult) — produtos individuais (melhor para stock)
            ProductSeed("ADULT-DRINK-PEPSI", "Pepsi-Cola", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-PEPSI-ZERO", "Pepsi-Cola Zero", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-LIPTON-PESSEGO", "Lipton Pêssego", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-LIPTON-LIMAO", "Lipton Limão", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-LIPTON-MANGA", "Lipton Manga", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-7UP", "7-up", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-SUMOL-LARANJA", "Sumol Laranja", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-SUMOL-ANANAS", "Sumol Ananás", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-GUARANA", "Guaraná", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-CERVEJA-033", "Cerveja 0,33cl", "bebidas", "single", "Sagres, Superbock Zero, Superbock, Superbock Preta", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-IMPERIAL", "Imperial", "bebidas", "single", adult_price="1.50"),
            ProductSeed("ADULT-DRINK-PRINCIPE", "Principe", "bebidas", "single", adult_price="2.00"),
            ProductSeed("ADULT-DRINK-CANECA", "Caneca", "bebidas", "single", adult_price="2.90"),
            ProductSeed("ADULT-DRINK-BOHEMIA", "Bohemia", "bebidas", "single", "Original", adult_price="2.50"),
            ProductSeed("ADULT-DRINK-AGUA-05", "Água 0,5L", "bebidas", "single", adult_price="1.50"),
            ProductSeed("ADULT-DRINK-MONSTER-500", "Monster Energy 500 ml", "bebidas", "single", adult_price="2.60"),

            # Vinhos
            ProductSeed("ADULT-VINHO-CASA-TINTO", "Vinho da casa tinto", "vinhos", "single", adult_price="7.00"),
            ProductSeed("ADULT-VINHO-CASA-BRANCO", "Vinho da casa branco", "vinhos", "single", adult_price="7.00"),

            # Sangrias
            ProductSeed("ADULT-SANGRIA-ESPUMANTE-1L", "Sangria espumante com frutos vermelhos 1 litro", "sangrias", "single", adult_price="10.00"),
            ProductSeed("ADULT-SANGRIA-TINTO-1L", "Sangria vinho tinto 1 litro", "sangrias", "single", adult_price="8.00"),
            ProductSeed("ADULT-SANGRIA-BRANCO-1L", "Sangria vinho branco 1 litro", "sangrias", "single", adult_price="8.00"),
            ProductSeed("ADULT-SANGRIA-ESPUMANTE-2L", "Sangria espumante com frutos vermelhos 2 litros", "sangrias", "single", adult_price="18.00"),
            ProductSeed("ADULT-SANGRIA-TINTO-2L", "Sangria vinho tinto 2 litros", "sangrias", "single", adult_price="15.00"),
            ProductSeed("ADULT-SANGRIA-BRANCO-2L", "Sangria vinho branco 2 litros", "sangrias", "single", adult_price="15.00"),

            # Sidras
            ProductSeed("ADULT-SIDRA-BANDIDA", "Bandida do Pomar", "sidras", "single", adult_price="2.50"),
            ProductSeed("ADULT-SIDRA-SUMERSBY", "Sumersby", "sidras", "single", adult_price="3.00"),
            ProductSeed("ADULT-SIDRA-EXTREME-BANDIDA", "Extreme Bandida do Pomar", "sidras", "single", adult_price="3.50"),
            ProductSeed("ADULT-SIDRA-EXTREME-SUMERSBY", "Extreme Sumersby", "sidras", "single", adult_price="4.00"),
            ProductSeed("ADULT-SIDRA-DESPERADOS", "desperados", "sidras", "single", adult_price="3.50"),

            # Entradas
            ProductSeed("ADULT-ENTRADA-COGUMELOS-BULHAO", "Cogumelos à Bulhão Pato", "entradas", "single", adult_price="6.00"),
            ProductSeed("ADULT-ENTRADA-BATATA-CHEDDAR-BACON", "Batata com Cheddar e Bacon", "entradas", "single", adult_price="5.00"),
            ProductSeed("ADULT-ENTRADA-NUGGETS", "Nuggets", "entradas", "single", adult_price="2.50"),
            ProductSeed("ADULT-ENTRADA-NUGGETS-BROCOLOS", "Nuggets de Broculos", "entradas", "single", adult_price="3.00"),
            ProductSeed("ADULT-ENTRADA-AROS-CEBOLA", "Aros Cebola", "entradas", "single", adult_price="2.50"),

            # Substituições
            ProductSeed(
                "ADULT-SUBS-BATATA-CHEDDAR-BACON",
                "Substituir batatas do menu com batata com cheddar e bacon (2 pessoas)",
                "substituicoes",
                "single",
                adult_price="4.00",
            ),
            ProductSeed("ADULT-SUBS-BATATA-DOCE", "Substituir Batata por batata doce", "substituicoes", "single", adult_price="2.50"),

            # Sobremesas
            ProductSeed("ADULT-DESSERT-MOUSSE-CHOC", "Mousse de chocolate caseira", "sobremesas", "single", adult_price="3.50"),
            ProductSeed("ADULT-DESSERT-MOUSSE-OREO", "Mousse de Oreo", "sobremesas", "single", adult_price="3.50"),
        ]

        # English comment: Kids menu list (sandwich + menu). Snacks/drinks/extras also have kids pricing.
        kids_products: list[ProductSeed] = [
            # Burgers (kids)
            ProductSeed("KIDS-CHEESE-SANDWICH", "Cheese (Sandwich)", "hamburgueres-crianca", "single", "Carne, cheddar, maionese e ketchup", kids_price="1.90"),
            ProductSeed("KIDS-CHEESE-MENU", "Cheese (Menu Kids)", "hamburgueres-crianca", "combo", "Sandwich + acompanhamento + bebida", kids_price="4.90"),

            ProductSeed("KIDS-DOUBLE-CHEESE-SANDWICH", "Double Cheeseburger (Sandwich)", "hamburgueres-crianca", "single", "Pão, 2 carnes, 2 cheddar, maionese e ketchup", kids_price="4.20"),
            ProductSeed("KIDS-DOUBLE-CHEESE-MENU", "Double Cheeseburger (Menu Kids)", "hamburgueres-crianca", "combo", "Sandwich + acompanhamento + bebida", kids_price="6.90"),

            ProductSeed("KIDS-TRIPLE-CHEESE-SANDWICH", "Triple Cheeseburger (Sandwich)", "hamburgueres-crianca", "single", "Pão, três carnes, três cheddar, maionese e ketchup", kids_price="5.20"),
            ProductSeed("KIDS-TRIPLE-CHEESE-MENU", "Triple Cheeseburger (Menu Kids)", "hamburgueres-crianca", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.90"),

            ProductSeed("KIDS-ROYAL-CHEESE-SANDWICH", "Royal Cheese (Sandwich)", "hamburgueres-crianca", "single", "Pão, duas carnes, dois flamengo, alface, tomate e maionese", kids_price="5.10"),
            ProductSeed("KIDS-ROYAL-CHEESE-MENU", "Royal Cheese (Menu Kids)", "hamburgueres-crianca", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-NUGGETS-SANDWICH", "Nuggets (Sandwich)", "hamburgueres-crianca", "single", "Quatro unidades de nuggets de frango", kids_price="1.90"),
            ProductSeed("KIDS-NUGGETS-MENU", "Nuggets (Menu Kids)", "hamburgueres-crianca", "combo", "4 nuggets + acompanhamento + bebida", kids_price="4.90"),

            ProductSeed("KIDS-CHICKEN-SANDWICH", "Chicken (Sandwich)", "hamburgueres-crianca", "single", "Pão, frango panado, alface e maionese", kids_price="4.20"),
            ProductSeed("KIDS-CHICKEN-MENU", "Chicken (Menu Kids)", "hamburgueres-crianca", "combo", "Sandwich + acompanhamento + bebida", kids_price="6.90"),

            ProductSeed("KIDS-DELIGHT-SANDWICH", "Delight (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, frango grelhado, alface e molho de alho", kids_price="5.10"),
            ProductSeed("KIDS-DELIGHT-MENU", "Delight (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-MYSTIC-BACON-SANDWICH", "Mystic Bacon (Sandwich)", "hamburgueres-soberbos", "single", "Pão, panado de frango, alface, tomate, flamengo, bacon e maionese", kids_price="5.10"),
            ProductSeed("KIDS-MYSTIC-BACON-MENU", "Mystic Bacon (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-TEXAS-SANDWICH", "Texas (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, carne grande, dois cheddar, dois aros de cebola e molho barbecue", kids_price="5.10"),
            ProductSeed("KIDS-TEXAS-MENU", "Texas (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-COGUMELOS-SANDWICH", "Cogumelos (Sandwich)", "hamburgueres-momentos", "single", "Pão grande, carne grande e molho de natas com cogumelos", kids_price="6.50"),
            ProductSeed("KIDS-COGUMELOS-MENU", "Cogumelos (Menu Kids)", "hamburgueres-momentos", "combo", "Sandwich + acompanhamento + bebida", kids_price="8.95"),

            ProductSeed("KIDS-BIG-EXTREME-SANDWICH", "Big Extreme (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, carne grande, alface, tomate, cebola, flamengo e molho Big", kids_price="5.10"),
            ProductSeed("KIDS-BIG-EXTREME-MENU", "Big Extreme (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-BIG-BACON-L-SANDWICH", "Big Bacon L (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, carne grande, cheddar, 3 tiras bacon, maionese e ketchup", kids_price="5.10"),
            ProductSeed("KIDS-BIG-BACON-L-MENU", "Big Bacon L (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            ProductSeed("KIDS-BIG-BACON-XL-SANDWICH", "Big Bacon XL (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, duas carnes grandes, dois cheddar, seis tiras bacon, maionese e ketchup", kids_price="6.70"),
            ProductSeed("KIDS-BIG-BACON-XL-MENU", "Big Bacon XL (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="9.15"),

            ProductSeed("KIDS-BIG-BACON-XXL-SANDWICH", "Big Bacon XXL (Sandwich)", "hamburgueres-soberbos", "single", "Pão grande, três carnes grandes, três cheddar, nove tiras bacon, maionese e ketchup", kids_price="9.60"),
            ProductSeed("KIDS-BIG-BACON-XXL-MENU", "Big Bacon XXL (Menu Kids)", "hamburgueres-soberbos", "combo", "Sandwich + acompanhamento + bebida", kids_price="12.20"),

            ProductSeed("KIDS-HIPHOP-SANDWICH", "HipHop (Sandwich)", "hamburgueres-momentos", "single", "Pão grande, carne grande, cebola frita, tomate, ovo estrelado, bacon, cheddar, maionese e ketchup", kids_price="6.50"),
            ProductSeed("KIDS-HIPHOP-MENU", "HipHop (Menu Kids)", "hamburgueres-momentos", "combo", "Sandwich + acompanhamento + bebida", kids_price="9.00"),

            ProductSeed("KIDS-FUNK-SANDWICH", "Funk (Sandwich)", "hamburgueres-momentos", "single", "Pão grande, panado de frango, cebola frita, tomate, alface, cheddar, ovo estrelado, maionese e ketchup", kids_price="6.50"),
            ProductSeed("KIDS-FUNK-MENU", "Funk (Menu Kids)", "hamburgueres-momentos", "combo", "Sandwich + acompanhamento + bebida", kids_price="9.00"),

            # Vegetarianos (kids)
            ProductSeed("KIDS-ESPINAFRE-SANDWICH", "Espinafre (Sandwich)", "hamburgueres-vegetarianos", "single", "Pão, panado de espinafres, alface, tomate e maionese", kids_price="4.20"),
            ProductSeed("KIDS-ESPINAFRE-MENU", "Espinafre (Menu Kids)", "hamburgueres-vegetarianos", "combo", "Sandwich + acompanhamento + bebida", kids_price="6.90"),

            ProductSeed("KIDS-LEGUMES-SANDWICH", "Legumes (Sandwich)", "hamburgueres-vegetarianos", "single", "Pão, panado de legumes, alface, tomate e maionese", kids_price="5.10"),
            ProductSeed("KIDS-LEGUMES-MENU", "Legumes (Menu Kids)", "hamburgueres-vegetarianos", "combo", "Sandwich + acompanhamento + bebida", kids_price="7.80"),

            # Snacks / Acompanhamentos / Extras / Bebidas / Sobremesas (kids list)
            ProductSeed("KIDS-SNACK-AROS-CEBOLA", "Aros de Cebola", "snacks", "single", "5 unidades", kids_price="1.90"),
            ProductSeed("KIDS-SNACK-NUGGETS-FRANGO", "Nuggets de Frango", "snacks", "single", "4 unidades", kids_price="1.90"),

            ProductSeed("KIDS-SIDE-BATATA-FRITA", "Batata frita", "acompanhamentos", "single", kids_price="1.90"),
            ProductSeed("KIDS-SIDE-BATATA-FRITA-GRANDE", "Batata frita grande", "acompanhamentos", "single", kids_price="2.70"),
            ProductSeed("KIDS-SIDE-SALADA", "Salada alface, tomate e cebola", "acompanhamentos", "single", kids_price="3.00"),

            ProductSeed(
                "KIDS-ENTRADA-BATATA-CHEDDAR-BACON",
                "Batata com Cheddar e Bacon (Kids)",
                "entradas",
                "single",
                kids_price="5.00",
            ),

            ProductSeed("KIDS-EXTRA-INGREDIENTE", "Ingrediente extra", "extras", "single", "Alface, tomate, milho, cenoura, queijo, cebola e cebola frita", kids_price="0.80"),
            ProductSeed("KIDS-EXTRA-OVO-ESTRELADO", "Ovo estrelado", "extras", "single", kids_price="1.20"),
            ProductSeed("KIDS-EXTRA-BACON", "Bacon", "extras", "single", kids_price="1.20"),
            ProductSeed("KIDS-EXTRA-CEBOLA-CHAPA", "Cebola na chapa", "extras", "single", kids_price="1.20"),
            ProductSeed("KIDS-EXTRA-MOLHOS-PRIME", "Molho Big, Alho e Barbecue", "extras", "single", kids_price="0.80"),
            ProductSeed("KIDS-EXTRA-MOLHOS-SIMPLES", "Maionese, ketchup e Mostarda", "extras", "single", kids_price="0.40"),

            # Refrigerantes (kids) — produtos individuais (melhor para stock)
            ProductSeed("KIDS-DRINK-COCA", "Coca-Cola", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-COCA-ZERO", "Coca-Cola Zero", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-NESTEA-PESSEGO", "Nestea Pêssego", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-NESTEA-LIMAO", "Nestea Limão", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-NESTEA-MANGA-ANANAS", "Nestea Manga Ananás", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-SPRITE", "Sprite", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-FANTA-LARANJA", "Fanta Laranja", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-FANTA-ANANAS", "Fanta Ananás", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-FANTA-MARACUJA", "Fanta Maracujá", "bebidas", "single", kids_price="1.70"),
            ProductSeed("KIDS-DRINK-AGUA-05", "Água 0,5L", "bebidas", "single", kids_price="1.50"),
            ProductSeed("KIDS-DRINK-COCA-ENERGY-250", "Coca-Cola Energy 250 ml", "bebidas", "single", kids_price="2.60"),
            ProductSeed("KIDS-DRINK-MONSTER-500", "Monster Energy 500 ml", "bebidas", "single", kids_price="2.60"),

            ProductSeed("KIDS-DESSERT-BABA-CAMELO", "baba de camelo caseira", "sobremesas", "single", kids_price="3.50"),
            ProductSeed("KIDS-DESSERT-MOUSSE-CHOC", "Mousse de chocolate caseira", "sobremesas", "single", kids_price="3.50"),
        ]

        all_products = adult_products + kids_products

        # ----------------------------
        # 4) Create products + prices
        # ----------------------------
        prod_by_sku: dict[str, Product] = {}

        for p in all_products:
            existing = Product.objects.filter(sku=p.sku).only("barcode").first()
            if existing and existing.barcode:
                barcode = existing.barcode
            else:
                barcode = allocator.allocate(p.sku)

            base_price = Decimal(p.adult_price or p.kids_price or "0.00")

            obj, _ = Product.objects.update_or_create(
                sku=p.sku,
                defaults={
                    "name": p.name,
                    "description": p.description,
                    "category": cat_by_slug[p.category_slug],
                    "base_price": base_price,
                    "status": Product.Status.ACTIVE,
                    "is_sellable": True,
                    "product_type": p.product_type,
                    "barcode": barcode,
                },
            )
            prod_by_sku[obj.sku] = obj

            if p.adult_price is not None:
                ProductPrice.objects.update_or_create(
                    product=obj,
                    tier=ProductPrice.Tier.ADULT,
                    valid_from=now,
                    defaults={"price": Decimal(p.adult_price)},
                )
            if p.kids_price is not None:
                ProductPrice.objects.update_or_create(
                    product=obj,
                    tier=ProductPrice.Tier.KIDS,
                    valid_from=now,
                    defaults={"price": Decimal(p.kids_price)},
                )

        # ----------------------------
        # 4.1) Menu differentiation (default vs student)
        # ----------------------------
        # - default profile: adult products only, explicit category ordering
        # - student profile: kids menu — hamburgueres + outras categorias visíveis
        #   - adult products are hidden
        #   - kids products are visible and ordered

        student_profile = MenuProfile.objects.filter(slug="student").first()
        if student_profile:
            # Hide all non-burger root categories for student
            hide_root_slugs = [
                "vinhos",
                "sangrias",
                "sidras",
                "substituicoes",
            ]
            for i, slug in enumerate(hide_root_slugs, start=100):
                c = cat_by_slug.get(slug)
                if not c:
                    continue
                MenuCategoryVisibility.objects.update_or_create(
                    profile=student_profile,
                    category=c,
                    defaults={"is_visible": False, "sort_order": i},
                )

            # Ensure hamburgers root + its subcategories are visible and ordered
            visible_category_order = [
                ("entradas", 0),
                ("hamburgueres", 10),
                ("hamburgueres-crianca", 20),
                ("hamburgueres-soberbos", 30),
                ("hamburgueres-momentos", 40),
                ("hamburgueres-vegetarianos", 50),
                ("acompanhamentos", 60),
                ("extras", 70),
                ("bebidas", 80),
                ("sobremesas", 90),
                ("snacks", 95),
            ]
            for slug, order in visible_category_order:
                c = cat_by_slug.get(slug)
                if not c:
                    continue
                MenuCategoryVisibility.objects.update_or_create(
                    profile=student_profile,
                    category=c,
                    defaults={"is_visible": True, "sort_order": order},
                )

            # Product visibility rules for student: hide all adult products
            # By default products are visible; we must explicitly hide adult SKUs.
            for p in adult_products:
                prod = prod_by_sku.get(p.sku)
                if not prod:
                    continue
                MenuProductVisibility.objects.update_or_create(
                    profile=student_profile,
                    category=prod.category,
                    product=prod,
                    defaults={"is_visible": False, "sort_order": 9999},
                )

            # Product ordering for student: show kids sandwiches first, then kids menus.
            # We set explicit sort_order so the UI can render in a stable order.
            kid_sort = 0
            for p in kids_products:
                prod = prod_by_sku.get(p.sku)
                if not prod:
                    continue

                # sandwiches first, menus after
                is_menu = p.sku.endswith("-MENU")
                sort_order = (1000 + kid_sort) if is_menu else kid_sort

                MenuProductVisibility.objects.update_or_create(
                    profile=student_profile,
                    category=prod.category,
                    product=prod,
                    defaults={"is_visible": True, "sort_order": sort_order},
                )

                kid_sort += 1
        default_profile = MenuProfile.objects.filter(slug="default").first()
        if default_profile:
            # Ordenação explícita das categorias para o perfil adulto
            default_category_order = [
                ("entradas", 0),
                ("hamburgueres", 10),
                ("hamburgueres-crianca", 20),
                ("hamburgueres-soberbos", 30),
                ("hamburgueres-momentos", 40),
                ("hamburgueres-vegetarianos", 50),
                ("extras", 60),
                ("acompanhamentos", 70),
                ("sobremesas", 80),
                ("bebidas", 90),
                ("sangrias", 100),
                ("vinhos", 110),
                ("sidras", 120),
                ("substituicoes", 130),
            ]
            for slug, order in default_category_order:
                c = cat_by_slug.get(slug)
                if not c:
                    continue
                MenuCategoryVisibility.objects.update_or_create(
                    profile=default_profile,
                    category=c,
                    defaults={"is_visible": True, "sort_order": order},
                )

            # English comment: Default profile must show only adult products.
            # English comment: Explicitly hide all kids SKUs to avoid "default visible" leakage.
            for p in kids_products:
                prod = prod_by_sku.get(p.sku)
                if not prod:
                    continue
                MenuProductVisibility.objects.update_or_create(
                    profile=default_profile,
                    category=prod.category,
                    product=prod,
                    defaults={"is_visible": False, "sort_order": 9999},
                )

            # English comment: Optional stable ordering for adult products (keeps UI predictable).
            sort = 0
            for p in adult_products:
                prod = prod_by_sku.get(p.sku)
                if not prod:
                    continue
                MenuProductVisibility.objects.update_or_create(
                    profile=default_profile,
                    category=prod.category,
                    product=prod,
                    defaults={"is_visible": True, "sort_order": sort},
                )
                sort += 1

        # ----------------------------
        # 5) Ingredients (for burger composition)
        # ----------------------------
        # Create a minimal ingredient set used in burger composition.
        ingredient_names = {
            "Pão",
            "Pão grande",
            "Pão brioche",
            "Pão preto",
            "Carne",
            "Carne grande",
            "Carne plus",
            "Frango panado",
            "Frango grelhado",
            "Hambúrguer de camarão",
            "Cheddar",
            "Flamengo",
            "Queijo",
            "Queijo emental",
            "Queijo brie",
            "Queijo raclete",
            "Mozarela fresca",
            "Rúcula",
            "Alface",
            "Tomate",
            "Cebola",
            "Cebola frita",
            "Cebola roxa",
            "Cebola na chapa",
            "Pickles",
            "Bacon",
            "Ovo estrelado",
            "Fiambre",
            "Batata palha",
            "Molho Big",
            "Molho de alho",
            "Molho barbecue",
            "Maionese",
            "Ketchup",
            "Mostarda",
            "Sweet chilli",
            "Molho boom boom",
            "Molho de natas com cogumelos",
            "Cogumelos à bulhão pato",
            "Geleia de ananás com pimenta",
            "Farofa de bacon",
            "Bacon jam",
            "Pesto de manjericão",
            "Salada caprese",
            "Salada de mamão",
            "Pepino",
        }

        ing_by_name: dict[str, Ingredient] = {}
        for name in sorted(ingredient_names):
            ing, _ = Ingredient.objects.update_or_create(name=name, defaults={"is_active": True})
            ing_by_name[name] = ing

        # ----------------------------
        # 6) Burger default ingredients (composition shown in frontend)
        # ----------------------------
        # We keep this minimal and consistent with your text descriptions.
        burger_compositions: list[BurgerComposition] = [
            BurgerComposition("ADULT-BURGER-CHEESE", ["Pão", "Carne", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-DOUBLE-CHEESE", ["Pão", "Carne", "Carne", "Cheddar", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-TRIPLE-CHEESE", ["Pão", "Carne", "Carne", "Carne", "Cheddar", "Cheddar", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-CHICKEN", ["Pão", "Frango panado", "Alface", "Maionese"]),

            BurgerComposition("ADULT-BURGER-DELIGHT", ["Pão grande", "Frango grelhado", "Alface", "Molho de alho"]),
            BurgerComposition("ADULT-BURGER-TEXAS", ["Pão grande", "Carne grande", "Cheddar", "Cheddar", "Molho barbecue"]),
            BurgerComposition("ADULT-BURGER-BIG-EXTREME", ["Pão grande", "Carne grande", "Alface", "Tomate", "Cebola", "Flamengo", "Molho Big"]),
            BurgerComposition("ADULT-BURGER-BIG-BACON-L", ["Pão grande", "Carne grande", "Cheddar", "Bacon", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-BIG-BACON-XL", ["Pão grande", "Carne grande", "Carne grande", "Cheddar", "Cheddar", "Bacon", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-BIG-BACON-XXL", ["Pão grande", "Carne grande", "Carne grande", "Carne grande", "Cheddar", "Cheddar", "Cheddar", "Bacon", "Maionese", "Ketchup"]),

            BurgerComposition("ADULT-BURGER-COGUMELOS", ["Pão grande", "Carne plus", "Molho de natas com cogumelos"]),
            BurgerComposition("ADULT-BURGER-BLACK", ["Pão preto", "Carne plus", "Rúcula", "Flamengo", "Cogumelos à bulhão pato", "Maionese"]),
            BurgerComposition("ADULT-BURGER-HIPHOP", ["Pão grande", "Carne plus", "Cebola frita", "Tomate", "Ovo estrelado", "Bacon", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-FUNK", ["Pão grande", "Frango panado", "Cebola frita", "Tomate", "Alface", "Cheddar", "Ovo estrelado", "Maionese", "Ketchup"]),
            BurgerComposition("ADULT-BURGER-ROLOTE", ["Pão grande", "Carne plus", "Batata palha", "Alface", "Tomate", "Cebola na chapa", "Bacon", "Ovo estrelado", "Fiambre", "Queijo", "Maionese", "Ketchup"]),

            BurgerComposition("ADULT-BURGER-SWEET-HOT", ["Pão brioche", "Carne plus", "Geleia de ananás com pimenta", "Queijo emental", "Farofa de bacon"]),
            BurgerComposition("ADULT-BURGER-BACON-JAM", ["Pão brioche", "Carne plus", "Bacon jam", "Queijo emental", "Cebola roxa", "Sweet chilli"]),
            BurgerComposition("ADULT-BURGER-HONEY-BRIE", ["Pão brioche", "Carne plus", "Rúcula", "Tomate", "Queijo brie", "Cebola roxa", "Bacon"]),
            BurgerComposition("ADULT-BURGER-THAI", ["Pão brioche", "Sweet chilli", "Carne plus", "Queijo raclete", "Salada de mamão"]),
            BurgerComposition("ADULT-BURGER-CAPRESE", ["Pão brioche", "Carne plus", "Mozarela fresca", "Salada caprese", "Pesto de manjericão"]),
            BurgerComposition("ADULT-BURGER-CAMARAO", ["Pão", "Hambúrguer de camarão", "Rúcula", "Pepino", "Molho boom boom"]),

            BurgerComposition("ADULT-BURGER-ESPINAFRE", ["Pão", "Alface", "Tomate", "Maionese"]),
            BurgerComposition("ADULT-BURGER-LEGUMES", ["Pão grande", "Alface", "Tomate", "Maionese"]),

            # Kids (main ones)
            BurgerComposition("KIDS-CHEESE-SANDWICH", ["Pão", "Carne", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("KIDS-DOUBLE-CHEESE-SANDWICH", ["Pão", "Carne", "Carne", "Cheddar", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("KIDS-TRIPLE-CHEESE-SANDWICH", ["Pão", "Carne", "Carne", "Carne", "Cheddar", "Cheddar", "Cheddar", "Maionese", "Ketchup"]),
            BurgerComposition("KIDS-ROYAL-CHEESE-SANDWICH", ["Pão", "Carne", "Carne", "Flamengo", "Flamengo", "Alface", "Tomate", "Maionese"]),
            BurgerComposition("KIDS-CHICKEN-SANDWICH", ["Pão", "Frango panado", "Alface", "Maionese"]),
        ]

        for bc in burger_compositions:
            product = prod_by_sku.get(bc.sku)
            if not product:
                continue

            ProductDefaultIngredient.objects.filter(product=product).delete()
            for name in bc.ingredients:
                ing = ing_by_name.get(name)
                if not ing:
                    ing = Ingredient.objects.update_or_create(name=name, defaults={"is_active": True})[0]
                    ing_by_name[name] = ing
                ProductDefaultIngredient.objects.get_or_create(product=product, ingredient=ing)

        # ----------------------------
        # 7) Kids combos configuration (menu items)
        # ----------------------------
        # Minimal options: fries + drink.
        # We reuse existing products created above.
        def ensure_kids_menu_config(menu_sku: str) -> None:
            menu = prod_by_sku[menu_sku]

            g_side, _ = ComboChoiceGroup.objects.update_or_create(
                combo=menu,
                name="Acompanhamento",
                defaults={"min_select": 1, "max_select": 1, "sort_order": 0},
            )
            g_drink, _ = ComboChoiceGroup.objects.update_or_create(
                combo=menu,
                name="Bebida",
                defaults={"min_select": 1, "max_select": 1, "sort_order": 1},
            )

            # Side options
            ComboChoiceOption.objects.update_or_create(
                group=g_side,
                product=prod_by_sku["KIDS-SIDE-BATATA-FRITA"],
                defaults={"price_delta": Decimal("0.00"), "is_active": True},
            )

            # Drink options (kids) — refrigerantes individuais + água
            drink_option_skus = [
                "KIDS-DRINK-COCA",
                "KIDS-DRINK-COCA-ZERO",
                "KIDS-DRINK-NESTEA-PESSEGO",
                "KIDS-DRINK-NESTEA-LIMAO",
                "KIDS-DRINK-NESTEA-MANGA-ANANAS",
                "KIDS-DRINK-SPRITE",
                "KIDS-DRINK-FANTA-LARANJA",
                "KIDS-DRINK-FANTA-ANANAS",
                "KIDS-DRINK-FANTA-MARACUJA",
                "KIDS-DRINK-AGUA-05",
            ]

            for sku in drink_option_skus:
                if sku not in prod_by_sku:
                    continue
                ComboChoiceOption.objects.update_or_create(
                    group=g_drink,
                    product=prod_by_sku[sku],
                    defaults={"price_delta": Decimal("0.00"), "is_active": True},
                )

        kids_menu_skus = [
            "KIDS-CHEESE-MENU",
            "KIDS-DOUBLE-CHEESE-MENU",
            "KIDS-TRIPLE-CHEESE-MENU",
            "KIDS-ROYAL-CHEESE-MENU",
            "KIDS-NUGGETS-MENU",
            "KIDS-CHICKEN-MENU",
            "KIDS-DELIGHT-MENU",
            "KIDS-MYSTIC-BACON-MENU",
            "KIDS-TEXAS-MENU",
            "KIDS-COGUMELOS-MENU",
            "KIDS-BIG-EXTREME-MENU",
            "KIDS-BIG-BACON-L-MENU",
            "KIDS-BIG-BACON-XL-MENU",
            "KIDS-BIG-BACON-XXL-MENU",
            "KIDS-HIPHOP-MENU",
            "KIDS-FUNK-MENU",
            "KIDS-ESPINAFRE-MENU",
            "KIDS-LEGUMES-MENU",
        ]
        for sku in kids_menu_skus:
            if sku in prod_by_sku:
                ensure_kids_menu_config(sku)

        self.stdout.write(self.style.SUCCESS("✅ seed_commerce: catálogo completo (adult + kids)"))