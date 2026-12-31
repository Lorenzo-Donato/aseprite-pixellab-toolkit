# Bíblia da Nitpick Engine v2 & Retroalimentação de Assets — Alikhann

Documentação do ciclo fechado **Auditar → Nitpick Loop → Validar → Exportar → Integrar** que retroalimenta `aseprite-mcp`, `tools/art_toolkit` e o motor Godot 4.7.2.

## 1. Achados Reais que Originaram a v2

1. **Explosão de paleta em `detail.refine_pixel_craft()`:** sem limite de cores, `anao_heroico_m.png` subiu para **281 cores únicas** (acima da meta de `36` cores de objeto).
2. **Contornos monocromáticos `#131019`:** assets de cenário (`arvore_macieira`, `cesta_frutas`, `montanha_caverna`) e cavalaria (`mount_warhorse_iron`) registraram `sel_out_ratio = 0.00–0.03`.
3. **Ausência de guardas automáticos para pixels órfãos e ciano fora de mana** dentro da própria `detail.py`, e falta de acoplamento dinâmico de vento entre `WeatherFx` e `SceneryFx` no Godot.

## 2. Solução: `nitpick_refine_loop` (`aseprite_mcp/tools/detail.py`)

- **Sel-out quantizado:** deriva contornos seletivos com desvio de matiz (quente no lado iluminado, frio na sombra) e agrupa em `<= 6` tons compartilhados para elevar `sel_out_ratio` sem explodir a paleta.
- **Clamping determinístico de paleta (`max_colors`):** preserva cores frequentes e detalhes críticos (`<= 34` objetos, `<= 16` ícones, `<= 32` montarias, `<= 36` corpos).
- **Guardas de silhueta:** remove pixels órfãos (8 vizinhos, espelho exato de `tools/arte_confere.py`) e neutraliza ciano indevido quando `allow_cyan=False`.
- **Rollback seguro:** aceita cada passada apenas se o `craft_score` subir ou se um defeito rígido for corrigido.
- **Suporte a spritesheets:** processa células independentemente via `cell_width` / `cell_height`.

## 3. 4 Novos Marcos Heroicos (`environment.generate_landmark_structure`)

| Asset | Tipo | Dimensões | Estado (`CANON.md`) | Notas |
|---|---|---|---|---|
| `arvore_cerejeira_zarvia` | `zarvia_blossom_tree` | `112×122` | `PROTOTYPE` (Zárvia é `CANON`) | Copa rubra/rosa com pétalas na raiz e `sway: true` |
| `forja_ana` | `dwarf_forge` | `112×92` | `PROTOTYPE` | Fornalha acesa (`light`), bigorna no toco, barril de têmpera |
| `barraca_colheita` | `harvest_market_stall` | `128×96` | `PROTOTYPE` | Toldo listrado, frutas/legumes, lampião quente (`light`) |
| `portal_ruina_montanha` | `ruin_mountain_portal` | `240×198` | `PROTOTYPE` | Montanha entrável com arco esculpido, runas e túnel `56×56` |

## 4. Sinergia no Motor Godot 4.7.2

- `WeatherFx.wind_intensity()` expõe a força do vento (`1.0` limpo → `1.35` garoa/vento → `1.75` chuva/neve → `2.8` tempestade/nevasca/tempestade de areia).
- `SceneryFx.current_sway_strength()` lê o nó irmão `"weather_fx"` dinamicamente (sem acoplamento estático de classe, preservando o ciclo máximo `10` em `tools/fitness.py`) e acelera o balanço das árvores e lavouras em tempestades.

## 5. CLI & Macaquinho #19

```powershell
python -m tools.art_toolkit nitpick-qa
python -m tools.art_toolkit nitpick-export
python -m tools.art_toolkit chaos --seed 42 --rounds 120
```

O **Macaquinho #19 (`nitpick_feedback_loop_qa`)** testa redução de paleta (`>90 → <=32` cores), limpeza de órfãos e ciano, os 4 marcos heroicos (com corredor A* livre em `ruin_mountain_portal`) e os PNGs exportados em `assets/objects/`.
