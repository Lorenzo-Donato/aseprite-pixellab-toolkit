# Extensões Stray Byte Studios para `aseprite-mcp`

Módulos autorais criados sobre [`diivi/aseprite-mcp`](https://github.com/diivi/aseprite-mcp) (branch local `straybyte/anatomy-coherence` @ `8108b05`).

## Módulos incluídos (`aseprite_mcp_tools/`)

| Módulo | Ferramentas principais | Função |
|---|---|---|
| `anatomy.py` | `check_direction_coherence`, `analyze_anatomy_proportions`, `create_anatomy_template`, `convert_reference_to_study` | Coerência 8 direções, proporções e estudos de referência |
| `vfx.py` | `generate_particle_vfx`, `generate_projectile_vfx`, `audit_vfx_sheet`, `export_vfx_strip` | Partículas, projéteis em loop e auditoria de VFX |
| `fencing.py` | `generate_weapon_smear`, `create_fencing_pose_sheet`, `audit_attack_motion`, `generate_impact_fx` | 14 estilos de *smear* (HEMA, boxe, katana, machado enforcado) e FX de impacto (`wall_clang`, `boxing_ko`, `dagger_crit`, `axe_trip`) |
| `animatic.py` | `create_animatic_storyboard`, `pixelize_render_sequence`, `audit_animatic_film`, `export_cine_strip` | Storyboards, conversão Blender → pixel-perfect (Bayer 4×4 fixo) e exportação `CineScreen` |
| `customization.py` | `audit_head_strip`, `pack_head_strip_to_aseprite` | Auditoria de tiras `448×56` (escala de cinza, simetria, alfa binário) e empacotamento `.aseprite` |
| `lighting.py` | `apply_pixel_lighting`, `compose_battle_diorama` | Luzes coloridas, *rim highlight*, sombra projetada e dioramas com Bayer 4×4 |
| `detail.py` | `analyze_pixel_craft_quality`, `refine_pixel_craft`, `nitpick_refine_loop` | `craft_score` (0–100), contorno seletivo quantizado (`sel-out`), orçamento de paleta, limpeza de órfãos/ciano e loop de refinamento |
| `blood.py` | `generate_blood_fx`, `generate_ground_decal`, `audit_blood_fx` | 8 FX 16+ de sangue/sangramento/veneno, 4 decals 3/4, modo grayscale tintável e auditoria |
| `hair.py` | `audit_hair_strip`, `enhance_hair_strands`, `generate_complex_hair` | Hair QA (0–100), reforço de fios/brilho anisotrópico e 10 cortes 3D em 8 direções |
| `cavalry.py` | `generate_mount_rig_sheet`, `compose_mounted_rider`, `audit_mounted_sprite`, `generate_stable_prop` | Montarias e cavaleiros em 8 direções reais (`SE/SW ≠ NE/NW`), espelho exato `NW/W/SW` e props de estábulo |
| `weather.py` | `generate_weather_particle_strip`, `generate_lightning_event`, `generate_weather_tile_overlay`, `compose_weather_scene`, `audit_weather_fx` | 10 partículas climáticas (neve fofa multi-escala + nevasca em pó Bayer 4×4), 4 variantes de raio × 3 paletas, 5 overlays toroidais loop-exatos e neblina Bayer 4×4 |
| `environment.py` | `generate_tree_sprite`, `generate_crop_sprite`, `generate_produce_icon`, `generate_mountain_structure`, `generate_landmark_structure`, `audit_environment_asset` | 7 árvores (+ variante colhida), 8 lavouras × 4 estágios, 15 ícones `28×28`, 5 montanhas (3 entráveis multi-box) e 4 marcos heroicos (`zarvia_blossom_tree`, `dwarf_forge`, `harvest_market_stall`, `ruin_mountain_portal`) |
| `cutscene.py` | `generate_cutscene_pose_sprite`, `audit_pose_silhouette`, `compose_cutscene_shot`, `audit_cutscene_qa`, `audit_cutscene_sequence` | 12 poses narrativas em 8 direções × 5 espécies (`80×80`), composição `320×180` `CineScreen`, QA 8 pilares e Regra dos 180° |
| `dragon.py` | `list_dragon_catalog`, `generate_dragon_sprite`, `audit_dragon_sprite` | 8 arquétipos ocidentais/orientais (`160×160` / ~128 px, 8 direções), 8 padrões × 8 temas, 4 animações e QA anatômico |
| `guide.py` | `animation_workflow_guide` | Guia contextual atualizado com todos os casos (`hair`, `cavalry`, `weather`, `environment_assets`, `nitpick`, `cutscene`, `dragon`, etc.) |

## Como instalar sobre `diivi/aseprite-mcp`

1. Copie os arquivos de `aseprite_mcp_tools/*.py` para `aseprite_mcp/tools/` no seu clone de `aseprite-mcp`.
2. Copie `tests/test_*.py` para `tests/`.
3. Em `aseprite_mcp/tools/__init__.py`, registre:

```python
from . import anatomy
from . import vfx
from . import fencing
from . import animatic
from . import customization
from . import lighting
from . import detail
from . import blood
from . import hair
from . import cavalry
from . import weather
from . import environment
from . import cutscene
from . import dragon
```

4. Rode os testes:

```powershell
uv run pytest tests/test_anatomy.py tests/test_vfx.py tests/test_fencing.py tests/test_animatic.py tests/test_customization.py tests/test_lighting.py tests/test_detail.py tests/test_blood.py tests/test_hair.py tests/test_cavalry.py tests/test_weather.py tests/test_environment.py tests/test_cutscene.py tests/test_dragon.py
```
