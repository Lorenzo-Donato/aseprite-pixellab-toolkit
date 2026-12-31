# Alikhann — Bíblia de Cinematografia e Animatic Engine (`docs/ANIMATIC_BIBLE.md`)

Guia técnico e criativo para cutscenes, atuação narrativa em pixel art, ponte **Blender 5.3 ↔ Aseprite MCP ↔ PixelLab (offline)** e avaliação honesta do **Smack Studio MCP**.

> **Preservação de produção:** nenhum arquivo em `assets/cine/*.png`, `data/quadros.json` ou `art_src/blender/kit.py` é alterado por este toolkit. Todos os estudos e demos ficam em `art_src/aseprite/cine_studies/` e `docs/art_reports/`.

---

## 1. Arquitetura Real de Cutscenes de Alikhann

- Roteiro: `story/cenas.txt` → compilado por `tools/cenas.py` para `data/cutscenes.json`.
- Player em runtime: `scripts/cine/cine.gd`, `scripts/cine/cine_screen.gd` e `scripts/cine/stage.gd`.
- Formato `CineScreen`: **320×180**, tiras de **8 colunas** (`COLS = 8`), metadados em `data/quadros.json` (`n`, `fps`, `y`).
- Auditoria ao vivo (**read-only**) das **9/9** placas existentes (`baixa`, `carta`, `carta_queimada`, `cascata`, `chegada`, `comporta`, `neblina`, `neblina_tiro`, `velas`):
  - **9/9 válidas** (`36–40` cores, `mean_boil_rate` entre `0.0003` e `0.0112`, `safe_zone_contrast_share` entre `0.6867` e `0.9301`, **9/9** com fonte `.aseprite` em `art_src/aseprite/cine/`).

---

## 2. Referências de Cinematografia em Pixel Art (6 vídeos analisados via metadados públicos)

| ID | Autor / Título | Princípios transferíveis aplicados ao Toolkit | Cena mapeada |
|---|---|---|---|
| `GJrAyQ5QTrk` | Bits & Beats — *Creepiest Idle Animation Ever (Blasphemous)* | Movimento secundário sutil de tecido atrasando 1–2 frames, holds lentos (`150–220 ms`), silhueta gótica forte em baixa luz | `blasphemous_idle` |
| `YMBXDLDju80` | Dreamscape Mixtape — *How I Make a Pixel Art Short Film* | Storyboard por beats (`duration_ms`), camadas multi-plano (`bg_far`, `bg_mid`, `actors`, `fx_overlay`), separação de valor | `standoff_dolly` |
| `NVNVJxZ6ks0` | Tim Morrow — *Monito - Pixel Art Film Animation* | Atuação clara entre 2 personagens (transferência de peso e contato), curva antecipação → esforço → acomodação | `lift_ally` |
| `Ua2EXkOmrpA` | Red Giraffe — *Pixel Perfect* | Grade inteira única (zero *mixels* em câmera), paleta travada no plano + dithering fixo em espaço de tela | `lift_ally_3d` |
| `frV2RJIs7pA` | Mamoruhik — *22 hours of Pixel art animation in 8 minutes* | Escalada energética em rituais/magia, partículas ao redor sem esconder rosto/mãos, continuidade de luminância | `channel_ritual` |
| `xd3qCSHqJ4I` | Luke Etcheverry — *Line* (playlist) | Linha de ação forte dentro da *safe zone* de letterbox (`y = 20..160`), contraste de espaçamento entre holds e picos | `ally_shield_brace` |

---

## 3. Pipeline Blender 5.3 ↔ Aseprite MCP ↔ PixelLab (Zero Créditos)

```text
Blender 5.3 headless (blender_acting_rig.py, -b --factory-startup, ALIKHANN_DEMO_*)
        │  PNG 320×180 Cycles CPU (reutiliza art_src/blender/kit.py sem editá-lo)
        ▼
aseprite-mcp (aseprite_mcp/tools/animatic.py)
  • pixelize_render_sequence  → paleta única travada + Bayer 4×4 fixo → .aseprite + strip 8-col
  • create_animatic_storyboard → 5 camadas (bg_far, bg_mid, actors, fx_overlay, camera_guides opaca)
  • audit_animatic_film        → resolução, paleta ≤48, boil ≤0.35, salto luma ≤105, safe zone ≥0.55
  • export_cine_strip          → PNG 8-col + entrada exata para data/quadros.json
        │
        ▼
Alikhann CineScreen (320×180, 8 colunas)
```

### Integração PixelLab (Offline / Read-Only)
- A conta PixelLab está sem créditos até **`2027-01-11`**.
- `export_pixellab_animatic_recipes()` faz **`0` chamadas externas** e gera `docs/art_reports/pixellab_animatic_recipes.json` com:
  - Paleta extraída localmente dos assets reais (`cascata.png`, `chegada.png`, `velas.png`, `tex_floor_trove.png`).
  - Esqueletos de **18 juntas COCO** vindos de `tools/rig/rig.py` para `lift_ally`, `channel_ritual` e `blasphemous_idle`, prontos para `animate_with_skeleton_v3` quando os créditos renovarem.

### Avaliação Honesta do Smack Studio MCP
- **Instalado localmente?** Sim (`C:\Program Files (x86)\Steam\steamapps\common\Smack Studio` e plugin em `~/.gemini/config/plugins/smack-studio`).
- **Exposto como MCP server nesta sessão?** **Não** — apenas subagentes (`smack-director`, `smack-rig-artist`, `smack-combat-designer`), sem servidor `smack-studio` em `<mcp_servers>`.
- **Recomendado para cutscenes de Alikhann?** **Não** como pipeline principal: o Smack Studio trabalha com rigs de lutadores 2.5D UE4 em vista lateral, enquanto as cutscenes de Alikhann são dioramas narrativos `320×180` com múltiplos atores e câmera livre. O fluxo nativo e sem perdas é **Blender 5.3 + Aseprite MCP + `tools/rig/rig.py`**.
- **Onde poderia somar no futuro:** prototipagem rápida de timing/frame-data de golpes laterais para estudo de combate.

---

## 4. Cenas de Atuação (`ACTING_SCENES`) e Regras de Animatic QA

1. `lift_ally` (10f @ 8 fps): 2 atores — ajoelhar → segurar → erguer → estabilizar (`contact_min_h <= 0.45 H`).
2. `channel_ritual` (10f @ 8 fps): canalização arcana com orbe ciano ascendente e runas orbitantes (`orb_rise > 0`).
3. `blasphemous_idle` (10f @ 6 fps): respiração lenta, capa atrasada e lanterna trêmula.
4. `standoff_dolly` (8f @ 8 fps): dolly inteiro entre dois duelistas (`Vom Tag` vs `Pflug`).
5. `ally_shield_brace` (8f @ 8 fps): guardião protegendo aliado ferido contra faíscas.

---

## 5. Comandos CLI

```powershell
$env:PYTHONUTF8="1"
$env:PYTHONUSERBASE="C:\Users\loren\AppData\Roaming\Python"

# Pipeline completo (5 acting rigs + auditoria de assets/cine + receitas PixelLab + Blender 5.3 + HTML lab)
python -m tools.art_toolkit animatic-qa

# Sem re-renderizar Blender
python -m tools.art_toolkit animatic-qa --skip-blender

# Apenas ponte Blender 5.3 -> Aseprite MCP
python -m tools.art_toolkit blender-pixel-demo

# Todos os 8 Macaquinhos do Caos (inclui animatic_engine)
python -m tools.art_toolkit chaos --seed 42 --rounds 120

# Testes unitários
python -m unittest tools.art_toolkit.test_animatic tools.art_toolkit.test_fencing tools.art_toolkit.test_chaos tools.art_toolkit.test_archery tools.art_toolkit.test_isok
```

Saídas visuais em `docs/art_reports/`:
- [animatic_acting_sheet.png](art_reports/animatic_acting_sheet.png)
- [blender_to_pixel_sheet.png](art_reports/blender_to_pixel_sheet.png)
- [animatic_lab.html](art_reports/animatic_lab.html)
- [animatic_qa.json](art_reports/animatic_qa.json)
- [pixellab_animatic_recipes.json](art_reports/pixellab_animatic_recipes.json)
