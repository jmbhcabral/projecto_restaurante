# Commerce App — Guia Operacional (Admin + POS + Fluxos)
> **Path:** `./djangoapp/commerce/README.md`
> **Objetivo:** Documentar a configuração do catálogo (produtos, menus, extras), e os fluxos principais (cart, checkout, impressão/fiscal), de forma a evitar enganos no dia-a-dia.

---

## 1) Visão geral do domínio

### Entidades principais
- **Product**: tudo o que pode ser vendido (hambúrguer, menu, bebida, extra fiscal, etc.)
- **Category**: agrupa produtos (Burgers, Bebidas, Extras, etc.)
- **ProductPrice**: histórico de preços por tier (`adult` / `kids`)
- **Ingredient**: ingrediente “de cozinha” (cheddar, bacon, cebola)
- **ProductDefaultIngredient**: ingredientes base incluídos por defeito num produto (ex: cheeseburger inclui cheddar)
- **AddOnGroup**: grupo de extras associado a um produto (ex: “Extras”, “Molhos”)
- **AddOnOption**: extra selecionável (liga a um `Ingredient` + preço do extra)
- **AddOnOption.fiscal_product** *(quando ativado)*: mapeia o extra para um **Product fiscal** com `sku/barcode`, para integração com faturação e impressão

### Carrinho e pedido
- **Cart**: carrinho ativo por utilizador autenticado ou por sessão (anónimo/POS)
- **CartItem**: linha do carrinho (produto principal — pode ser SINGLE ou COMBO)
- **CartItemAddOn**: extras escolhidos numa linha (AddOnOption + qty)
- **CartItemRemovedIngredient**: ingredientes removidos do “default” (ex: sem cheddar)
- **Order** / **OrderItem**: snapshot do carrinho no checkout

---

## 2) Pré-requisitos (setup técnico)

### A) Variáveis de ambiente
- `GCS_BUCKET_NAME` e `GCS_PUBLIC_BASE_URL` (para upload de imagens de produto)

### B) Migrações
Sempre que alterares modelos:

```bash
python manage.py makemigrations commerce
python manage.py migrate
```

---

## 3) Configuração do Catálogo (Admin)

> **Nota:** A gestão admin está protegida por `IsAccessRestricted` (grupo `acesso_restrito`).

### 3.1 Criar Categorias
Endpoint admin:
- `POST /api/commerce/admin/categories/`

Campos:
- `name` (ex: “Burgers”)
- `slug` (ex: “burgers”)

Boas práticas:
- Slugs estáveis e simples (sem acentos).

**Hierarquia (subcategorias)**
- A tabela `Category` suporta subcategorias via o campo `parent` (self FK).
- Exemplo:
  - `Hambúrgueres` (parent = null)
  - `Criança` (parent = Hambúrgueres)
  - `Soberbos` (parent = Hambúrgueres)
  - `Momentos` (parent = Hambúrgueres)
- Os produtos apontam sempre para uma `Category` (normalmente a subcategoria) através de `Product.category`.

---

### 3.2 Criar Produtos (SINGLE e COMBO)
Endpoint admin:
- `POST /api/commerce/admin/products/`

Campos principais:
- `sku` (obrigatório, único)
- `name`
- `description`
- `category`
- `base_price`
- `status` (`active|inactive`)
- `is_sellable` (true/false)
- `product_type` (`single|combo`)
- `barcode` *(recomendado para integração fiscal/impressão)*

**API (constituição do produto / ingredientes base)**
- O endpoint de detalhe do produto expõe `default_ingredients` (ingredientes base do hambúrguer):
  - `GET /api/commerce/products/{id}/`
- O payload inclui:
  - `default_ingredients: [{ id, name }, ...]`

> Nota: Os ingredientes base são mantidos em `ProductDefaultIngredient`.

#### Regras práticas
- **SINGLE**: hambúrguer, batata, bebida, “Extra Bacon (fiscal)”, etc.
- **COMBO**: menu completo (hambúrguer + batata + bebida)

✅ Recomendações para `sku`:
- `BURGER-CHEESE`
- `MENU-CHEESE`
- `EXTRA-BACON`
- `DRINK-COLA`

✅ Recomendações para `barcode`:
- usar EAN/UPC se existir
- ou um Code128 interno consistente (desde que o software fiscal aceite)

---

### 3.3 Upload de imagens do produto
Endpoint admin:
- `POST /api/commerce/admin/products/{product_id}/images/`

Form-data:
- `file` (obrigatório)
- `is_primary` (true/false)
- `order` (int)

Notas:
- Se `is_primary=true`, o sistema desmarca o primário anterior.

---

### 3.4 Definir ingredientes “base” do produto (para remover)
Endpoint admin:
- `POST /api/commerce/admin/default-ingredients/`

Campos:
- `product`
- `ingredient`

Exemplo:
- Cheeseburger inclui `cheddar`, `cebola`, etc.

**Importante**
- Só ingredientes definidos aqui devem ser removíveis no cart (`remove-ingredient`).

---

### 3.5 Criar ingredientes (cozinha)
Endpoint admin:
- `POST /api/commerce/admin/ingredients/`

Campos:
- `name`
- `is_active`

**Ingredientes compostos (receitas / BOM)**
- Um ingrediente pode ser composto por outros ingredientes (ex: `Molho da Casa`).
- Isto é suportado pelo modelo `IngredientComponent`:
  - `parent` = ingrediente composto
  - `component` = ingrediente base
  - `quantity` + `unit` (`g`, `ml`, `unit`)
- Regras:
  - não é permitido o ingrediente conter-se a si próprio
  - não são permitidos ciclos (A contém B e B contém A)
- No Django Admin, a receita é gerida no detalhe do `Ingredient` via inline de `IngredientComponent`.

---

### 3.6 Preços por tier (adult/kids)
Endpoint admin:
- `POST /api/commerce/admin/product-prices/`

Campos:
- `product`
- `tier` (`adult|kids`)
- `price`
- `valid_from`

Notas:
- O pricing resolve o último preço com `valid_from <= data`.

---

## 4) Extras (Add-ons) — como configurar corretamente

### 4.1 Criar AddOnGroup (grupo de extras por produto)
Endpoint admin:
- `POST /api/commerce/admin/addon-groups/`

Campos:
- `product` (o produto que vai ter extras)
- `name` (ex: “Extras”, “Molhos”)
- `min_select`, `max_select`

Exemplo:
- Product = `BURGER-CHEESE`
- Group = “Extras”
- `min_select=0`, `max_select=10`

---

### 4.2 Criar AddOnOption (opção de extra)
Endpoint admin:
- `POST /api/commerce/admin/addon-options/`

Campos:
- `group`
- `ingredient`
- `price`
- `is_active`
- `fiscal_product` *(recomendado quando o extra precisa barcode)*

#### Quando usar `fiscal_product`
Se o software de faturação exige barcode por extra, então:
1) Cria um Product SINGLE para o extra fiscal:
   - `sku=EXTRA-BACON`, `name=Extra Bacon`, `barcode=...`
2) No `AddOnOption` do ingrediente “Bacon”, define:
   - `fiscal_product = EXTRA-BACON`

✅ Resultado:
- Cozinha: extra continua ligado ao `Ingredient`
- Fiscal/Impressão: extra tem SKU/barcode via `Product`

---

## 5) Combos / Menus (COMBO) — configuração

### 5.1 Criar o produto COMBO
Cria um `Product` com `product_type=combo`.
Exemplo:
- `sku=MENU-CHEESE`
- `barcode` preenchido (recomendado)

### 5.2 Criar grupos de escolha (ComboChoiceGroup)
Endpoint admin:
- `POST /api/commerce/admin/combo-groups/`

Campos:
- `combo` (Product COMBO)
- `name` (ex: “Bebida”)
- `min_select` / `max_select`
- `sort_order`

### 5.3 Criar opções do grupo (ComboChoiceOption)
Endpoint admin:
- `POST /api/commerce/admin/combo-options/`

Campos:
- `group`
- `product` (Product SINGLE)
- `price_delta` (>= 0)
- `is_active`

Notas:
- `product` não pode ser outro combo.

---

## 6) Menu (visibilidade por perfil)

### Perfis
- `default`
- `student`

O menu “público”:
- `GET /api/commerce/menu/` → sempre default

O menu “me”:
- `GET /api/commerce/menu/me/`
  - se o user tiver entitlement student → `student`
  - senão → `default`

Admin:
- `menu-profiles` CRUD
- `bulk-upsert` para ordenar/esconder categorias e produtos por perfil

---

## 7) Fluxo POS / Cart (operacional)

### 7.1 Criar carrinho (POS onboarding)
Endpoint:
- `POST /api/commerce/cart/start/`

Body:
- `pricing_tier` (adult/kids)
- `service_mode` (counter/table)
- `fulfillment` (eat_in/takeaway)
- se mesa: `table_number`, `party_size`

Efeitos:
- fecha carrinho ativo anterior do mesmo owner (user/sessão)
- cria novo carrinho
- se balcão: atribui `counter_number` sequencial por dia

---

### 7.2 Obter carrinho ativo
Endpoint:
- `GET /api/commerce/cart/me/`

---

### 7.3 Adicionar item
Endpoint:
- `POST /api/commerce/cart/items/`

Body:
- `product_id`
- `quantity`
- `note` (opcional)
- `selections` (para combos)

Notas:
- `CartItem.unit_price` é snapshot do preço base (tier)
- Preço final no UI soma addons e deltas (calc_cart_item_unit_price)

---

### 7.4 Atualizar item (qty/note)
Endpoint:
- `PATCH /api/commerce/cart/items/{item_id}`

---

### 7.5 Remover item
Endpoint:
- `DELETE /api/commerce/cart/items/{item_id}`

---

### 7.6 Adicionar extra (addon)
Endpoint:
- `POST /api/commerce/cart/items/{item_id}/addons`

Body:
- `option_id`
- `quantity`

Validações:
- extra tem de pertencer ao produto (`option.group.product_id == item.product_id`)

---

### 7.7 Remover extra
Endpoint:
- `DELETE /api/commerce/cart/items/{item_id}/addons`

Body:
- `option_id`

---

### 7.8 “Sem ingrediente” (remover default ingredient)
Endpoint:
- `POST /api/commerce/cart/items/{item_id}/remove-ingredient`

Body:
- `ingredient_id`

Validação:
- só permite remover se o ingrediente existir em `ProductDefaultIngredient` do produto.

---

### 7.9 Alterar contexto do carrinho (tier/mode/fulfillment)
Endpoint:
- `PATCH /api/commerce/cart/context`

Campos:
- `pricing_tier`
- `service_mode`
- `fulfillment`
- `reprice_items` (true/false)

Regras:
- `fulfillment`: pode mudar sempre
- `pricing_tier`: se tiver itens, força repricing do snapshot base
- `service_mode`: se tiver itens, bloqueia a não ser que `reprice_items=true`

---

## 8) Checkout (criação de Order + snapshots)

Endpoint:
- `POST /api/commerce/checkout/checkout`

Efeitos:
- valida carrinho não vazio
- cria `Order`
- copia `CartItem` → `OrderItem`
- copia:
  - `CartItemAddOn` → `OrderItemAddOn` (snapshot)
  - `CartItemRemovedIngredient` → `OrderItemRemovedIngredient`
  - `CartItemComboSelection` → `OrderItemComboSelection`
- fecha o carrinho (`is_active=false`)

**Boas práticas**
- imprimir/faturar deve ser feito a partir do `Order` (estado consistente).

---

## 9) Payload preparado para impressão (frontend ESC/POS)

> Backend não imprime. Backend devolve JSON estruturado e o Next gera ESC/POS.

Endpoint (cart):
- `GET /api/commerce/cart/print-payload/`

O payload inclui:
- linhas do cart com `sku/barcode`
- addons com `fiscal_product` (`sku/barcode`) quando configurado
- lista `warnings` quando faltar barcode ou mapping

**Detalhes incluídos por linha (para UI/impressão)**
- `product_barcode` no item principal
- `addon.fiscal_*` nos extras (quando configurado)
- `removed_ingredients` para instruções de cozinha (ex: `SEM: Cheddar`)

### Warnings típicos
- `MISSING_PRODUCT_BARCODE`
- `MISSING_ADDON_FISCAL_PRODUCT`
- `MISSING_ADDON_BARCODE`

**Regra operacional**
- Se houver warnings, o POS deve alertar o operador antes de imprimir/faturar.

---

## 10) Checklist rápida de QA (manual)
1) Criar `Product` COMBO com barcode
2) Criar `Product` SINGLE “Extra Bacon” com barcode
3) Criar `AddOnOption` para “Bacon” e ligar `fiscal_product=Extra Bacon`
4) Cart start → add item → add addon → remove ingredient
5) `GET cart/me` confirma:
   - `product_barcode` aparece
   - `addon.fiscal_barcode` aparece
   - `removed_ingredients` aparece
6) `GET cart/print-payload` devolve `fiscal_lines` + warnings vazios
7) Checkout cria Order e snapshots

---

## 11) Convenções recomendadas
- `sku`: uppercase, sem espaços, estável
- `barcode`: único por produto
- `AddOnOption.fiscal_product`: obrigatório para extras que precisam entrar como linha no software de faturação
