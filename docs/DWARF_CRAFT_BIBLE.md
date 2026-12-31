# Bíblia de Engenharia & Arte — Anões Heroicos (Warcraft / Senhor dos Anéis)

> **Proveniência e direitos autorais:** Nenhuma imagem de Warcraft/Blizzard ou com marca d'água foi copiada para o repositório. As 7 referências enviadas pelo autor foram estudadas apenas em **princípios estruturais** (silhueta trapezoidal, nariz esculpido em 3 tons, sobrancelha em V, proporção densa da anã guerreira, tranças com anéis metálicos, botas dobradas com rebites). As 6 pranchas visuais salvas em `art_src/references/dwarf_folklore/` vêm exclusivamente de Wikimedia Commons sob licença aberta (`Public domain`, `CC0`, `CC BY 4.0`, `CC BY-SA 4.0`).

---

## 1. Diagnóstico do Problema Original

Em `main` (`b95609e`), o `anao` possuía `pieces: null` em `data/actors.json` e compartilhava a folha corporal humana (`skin0.png` + `iron_full.png`) apenas rebaixada em altura — causando a leitura de *"humano rebaixado e rechonchudo"* (ombros `24 px` em S, pescoço visível, mãos e botas finas, barbas genéricas).

---

## 2. Novos Arquétipos Anatômicos (`tools/art_toolkit/proportions.py`)

| Arquétipo | `H` | `shw` | `hipw` | `shoulder_width_px` | `hip_width_px` | Observação |
|---|---|---|---|---|---|---|
| `humano` (baseline) | `48.0` | `0.125` | `0.065` | `14` | `10` | Referência esguia |
| `anao` (atualizado) | `40.0` | `0.195` | `0.105` | `21` | `14` | Base oficial atualizada |
| `dwarf_heroic_m` | `39.0` | `0.208` | `0.108` | `22` | `14` | Ombros trapezoidais massivos, pescoço afundado |
| `dwarf_heroic_f` | `38.0` | `0.178` | `0.104` | `19` | `14` | **Anã atlética e densa** (não humana encolhida!) |
| `dwarf_ironbreaker` | `41.0` | `0.222` | `0.114` | `24` | `16` | Tanque blindado de montanha |

**Medição real nos sprites em `S` (incluindo ombreiras/machado):**
- Baseline humano rebaixado (`skin0.png + iron_full.png`): **`24 px`**
- Novo Anão Heroico M (`anao_heroico_m.png`): **`37 px`** (`+54%`)
- Nova Anã Heroica F (`anao_heroico_f.png`): **`31 px`** (`+29%`)

---

## 3. Anatomia Facial & Escultura em 3 Tons

Aplicada tanto em `tools/art_toolkit/dwarf_craft_engine.py` quanto no gerador oficial de `anao` em `tools/art_toolkit/customization_engine.py`:
- **Nariz bulboso proeminente:** ponte + ponta iluminada (`hi`/`tip`) + flancos (`mid`) + sombra nítida sob o septo (`dk`) visível em `S`, `SE` e `E`.
- **Arcada supraciliar em V (carrancuda):** sobrancelha espessa projetando sombra de 1 px sobre órbitas profundas com íris vívidas (azul-aço / esmeralda / âmbar-forja).
- **8 Rostos Esculpidos (`448×56`, 8 direções + `.aseprite` em `art_src/aseprite/dwarf_overhaul/faces/`):**
  - `anao_m_carrancudo`, `anao_m_veterano` (cicatriz diagonal), `anao_m_forjador` (fuligem de forja), `anao_m_anciao` (runa dourada na testa)
  - `anao_f_carrancudo`, `anao_f_veterano`, `anao_f_forjador`, `anao_f_anciao`

---

## 4. 8 Barbas Monumentais Tintáveis (`448×56`, Escala de Cinza Pura)

Todas em `art_src/aseprite/dwarf_overhaul/beards/` (`.png` + `.aseprite` 8 frames, `R == G == B`, alfa binário `0/255`, margem segura `≥ 2 px`, prontas para *tint* em *Ruivo Forja*, *Ouro Bronze*, *Carvão*, *Branco Ancião*):

1. `anao_barba_trancas_duplas` — Duas tranças grossas de peito + bigode chevron
2. `anao_barba_bigode_asa` — Bigode largo em asa + barba triangular espessa
3. `anao_barba_forja_tripla` — Três tranças espessas (central longa + flancos)
4. `anao_barba_vento_selvagem` — Barba volumosa varrida lateralmente pelo vento
5. `anao_barba_escudo_real` — Barba-escudo quadrada em camadas sobrepostas
6. `anao_barba_garfo` — Barba bifurcada em duas pontas robustas
7. `anao_barba_cinto` — Barba épica de ancião descendo até a linha do cinto
8. `anao_barba_trancas_aneis_f` — Duas tranças laterais grossas presas por anéis (anã / rosto limpo)

---

## 5. Fine Pixel Craft Engine no `aseprite-mcp` (`detail.py`)

Caminho: `C:\MCP\aseprite-mcp\aseprite_mcp\tools\detail.py` (`pytest: 231 passed, 14 skipped`).

- **`analyze_pixel_craft_quality(filename, cell_width=0, cell_height=0)`** — Calcula `craft_score` (0–100) a partir de: alfa binário, coesão de clusters, faixa de contraste (`P95 − P5`), razão de contorno seletivo (`sel_out_ratio`), pixels órfãos e L-doubles (`jaggie_doubles`).
- **`refine_pixel_craft(input_png, output_filename, light_dir="top_left", outline_mode="selective", form_shading=0.35, cleanup_jaggies=True, preserve_eyes=True)`** —
  1. Relevo direcional 3-tons em preenchimentos chapados (warm highlight / cool shadow hue-shift).
  2. Contorno seletivo (`sel-out`): arestas voltadas à luz mais claras/tintadas a partir do preenchimento interior; arestas de sombra mais frias e profundas.
  3. Limpeza segura de L-doubles sem abrir furos nem apagar olhos/rebites/fechos.
  4. Exporta `.png` ou `.aseprite` de 3 camadas (`craft_refined`, `sel_out_edges`, `highlight_pass`).

**Ganhos reais medidos nas folhas heroicas de 8 direções:**
- `anao_heroico_m`: `69.03 → 82.03` (**`+13.00`**), `sel_out_ratio`: `70.13%`
- `anao_heroico_f`: `67.61 → 80.92` (**`+13.31`**), `sel_out_ratio`: `67.18%`

---

## 6. Referências de Domínio Público / Licença Aberta (`dwarf_folklore`)

Total do catálogo atualizado: **`96` pranchas** em `art_src/references/catalog.json`.

| ID | Título (Wikimedia Commons) | Autor | Licença |
|---|---|---|---|
| `DWF-01` | *"Der Schmied" Fassade am Kanalplatz Nr. 2, Wolfsberg* | Naturpuur | `CC BY-SA 4.0` |
| `DWF-02` | `(2000)-forge.jpg` | user:Niladmirari | `Public domain` |
| `DWF-03` | `5502-smidse.jpg` | Museum Rotterdam | `CC0` |
| `DWF-04` | `A. Scheiner - Zlatovláska, ilustrace - str. 115.jpg` | Artuš Scheiner | `Public domain` |
| `DWF-05` | `A blacksmith's forge. Pen and ink drawing. Wellcome V0049598.jpg` | Historical | `CC BY 4.0` |
| `DWF-06` | `A blacksmith in front of his fire...` | Company School | `Public domain` |

---

## 7. Pranchas de Inspeção & Como Rodar

- [`docs/art_reports/dwarf_before_after_sheet.png`](art_reports/dwarf_before_after_sheet.png)
- [`docs/art_reports/dwarf_beards_faces_sheet.png`](art_reports/dwarf_beards_faces_sheet.png)
- [`docs/art_reports/dwarf_craft_closeup_sheet.png`](art_reports/dwarf_craft_closeup_sheet.png)
- [`docs/art_reports/dwarf_overhaul_qa.json`](art_reports/dwarf_overhaul_qa.json)

```powershell
$env:PYTHONUTF8="1"
$env:PYTHONUSERBASE="C:\Users\loren\AppData\Roaming\Python"
python -m tools.art_toolkit dwarf-craft-qa
python -m tools.art_toolkit chaos --seed 42 --rounds 120   # 13/13 Macaquinhos do Caos
```
