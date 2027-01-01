# Alikhann — Bíblia da Dragon & Great Beast Engine (`docs/DRAGON_ENGINE_BIBLE.md`)

Documentação artística, anatômica e de QA para criaturas colossais (~128 px em células `160×160`, 8 direções top-down 3/4, `PITCH = 20°`), cobrindo tradições **ocidentais**, **orientais** e **feras terrestres de grande porte**.

> **Preservação de produção:** nenhum asset em `assets/characters/`, `assets/fx/` ou `data/` do jogo é alterado por esta engine. Todos os packs editáveis ficam em `art_src/aseprite/dragon_pack/` e os relatórios visuais em `docs/art_reports/`.

---

## 1. Taxonomia Anatômica & Regras Verificadas pelo QA

### Tradição Ocidental & Feras Grandes
- **Dragão Ocidental (`western_dragon`):** hexápode clássico (**4 patas + 2 asas** de morcego), chifres varridos, cristas laterais e ponta de cauda em lança (`spade`).
- **Wyvern (`wyvern`):** tetrápode (**2 patas traseiras + 2 asas** que atuam como membros anteriores), corpo mais esguio, cauda longa com ferrão (`stinger`).
- **Drake (`drake`):** fera terrestre blindada sem asas (**4 patas, 0 asas**), dorso com placas ósseas e cauda em maça (`club`).
- **Lindworm (`lindworm`):** serpente terrestre sem asas com **2 patas dianteiras** curtas, locomoção em onda lateral S.
- **Amphiptere (`amphiptere`):** serpente alada (**0 patas + 2 asas** emplumadas), corpo fino e ondulante.

### Tradição Oriental (As Nove Semelhanças — *Jiǔ Sì*, Han / Wang Fu)
Cabeça de camelo, chifres de cervo (*antlers*), olhos penetrantes, orelhas de touro, pescoço e tronco serpentino sem asas, ventre segmentado, **81 escamas de carpa** (`carp_81`), garras de águia e patas de tigre, além de bigodes sensoriais (*barbels*) e a **Pérola Flamejante** (*Zhū* / *Yeouiju*).

- **Long Chinês (`long_chinese`):** **5 garras** (imperial), sem asas, chifres ramificados de cervo, bigodes duplos, crina e pérola luminosa.
- **Ryu Japonês (`ryu_japanese`):** **3 garras**, corpo em fita muito alongado, sem asas, crina e bigodes de tempestade/água.
- **Yong Coreano (`yong_korean`):** **4 garras**, sem asas, barba sob o queixo, bigodes e pérola *yeouiju*.

---

## 2. Escala `160×160` (~128 px) & Compatibilidade com Alikhann

- Alikhann já utiliza células **`160×160`** para o chefe `boss` em `data/rig.json` (dobro da célula `80×80` dos humanoides).
- A Dragon Engine gera sprites `160×160` mantendo o corpo da criatura dentro do orçamento **`38–132 px`** (alvo ~`120–128 px` na vista lateral) e margem de segurança de `2 px` nas bordas (zero `edge_bleed`), preservando a mesma densidade de pixels e câmera `PITCH = 20°` das 8 direções (`S, SE, E, NE, N, NW, W, SW`).
- **Alfa 100% binário (`0` ou `255`)**, contorno de 1 px com *clamping* de borda (sem *wrap* toroidal), serpentes com tronco unificado em ordem Z (zero anéis segmentados) e baforadas elementais (`flame`, `frost`, `storm`, `venom`) com dithering Bayer 4×4.

---

## 3. Matriz de 8 Padrões Procedurais × 8 Temas

- **Padrões (`PATTERNS`):** `imbricate`, `ridged_plate`, `carp_81`, `feather_scale`, `stripe_tiger`, `spotted_leopard`, `marbled_storm`, `ember_cracks`.
- **Temas (`THEMES`):** `ember`, `verdant`, `frost`, `storm`, `imperial_gold`, `ash`, `swamp`, `jade`.
- **Animações (`ANIMATIONS`):** `idle` (4f), `fly` (6f), `roar` (4f), `breath` (6f).

---

## 4. Proveniência das 30 Referências Abertas (Wikimedia Commons)

Coletadas via `tools/art_toolkit/reference_library.py` (`fetch_dragon_refs`) com filtro estrito de licenças abertas (`Public domain`, `CC0`, `CC BY`, `CC BY-SA`), registradas com autor, licença e URL em `art_src/references/catalog.json`:
- **`dragon_western` (`DRW-01`..`DRW-10`, 10 pranchas):** bestiários medievais, heráldica de dragões e wyverns, gravuras históricas (ex.: Cornelis Meijer 1691, iluminuras Wellcome/Google Art Project).
- **`dragon_eastern` (`DRE-01`..`DRE-10`, 10 pranchas):** dragões chineses, japoneses e motivos imperiais da dinastia Qing/Yongzheng e arte tradicional asiática.
- **`big_beast_anatomy` (`BBA-01`..`BBA-10`, 10 pranchas):** esqueletos de asa de morcego (*Chiroptera*, MAV-USP / Naturalis Biodiversity Center), anatomia de crocodilo-de-água-salgada e pranchas zoológicas históricas (*Description de l'Égypte*, Johann Daniel Meyer).

---

## 5. API `aseprite-mcp`, CLI & Macaquinho do Caos #21

### Ferramentas MCP (`aseprite_mcp/tools/dragon.py`)
- `list_dragon_catalog()`
- `generate_dragon_sprite(...)`
- `audit_dragon_sprite(...)`
- Guia contextual: `animation_workflow_guide("dragon")`

### CLI (`tools/art_toolkit`)
```powershell
python -m tools.art_toolkit fetch-dragon-refs
python -m tools.art_toolkit dragon-qa
python -m tools.art_toolkit chaos --seed 42 --rounds 40
```

### Macaquinho do Caos #21 (`dragon_great_beast_qa`)
Valida as 30 referências abertas de dragões/anatomia, todos os 8 pacotes `.png` + `.aseprite` (`160×160`), as regras anatômicas (patas/asas/garras), alfa binário e injeção de falhas (`half_alpha`, `edge_bleed`, violação taxonômica de patas/garras).

### Saídas Visuais (`docs/art_reports/`)
- `dragon_archetypes_catalog_sheet.png`
- `dragon_patterns_themes_sheet.png`
- `dragon_scale_comparison_sheet.png`
- `dragon_animations_sheet.png`
- `dragon_boss_demo.gif`
- `dragon_qa.json`
