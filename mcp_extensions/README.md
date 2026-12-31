# Extensões Stray Byte Studios para `aseprite-mcp`

Módulos autorais criados sobre [`diivi/aseprite-mcp`](https://github.com/diivi/aseprite-mcp) (branch local `straybyte/anatomy-coherence` @ `52a51d2`, **`pytest`: `235 passed, 14 skipped, 0 failed`**).

## Módulos incluídos (`aseprite_mcp_tools/`)

| Módulo | Ferramentas principais | Função |
|---|---|---|
| `anatomy.py` | `check_direction_coherence`, `analyze_anatomy_proportions`, `create_anatomy_template`, `convert_reference_to_study` | Coerência 8 direções, proporções e estudos de referência |
| `vfx.py` | `generate_particle_vfx`, `generate_projectile_vfx`, `audit_vfx_sheet`, `export_vfx_strip` | Partículas, projéteis em loop e auditoria de VFX |
| `fencing.py` | `generate_weapon_smear`, `create_fencing_pose_sheet`, `audit_attack_motion`, `generate_impact_fx` | 14 estilos de *smear* (HEMA, boxe, katana, machado enforcado) e FX de impacto (`wall_clang`, `boxing_ko`, `dagger_crit`, `axe_trip`) |
| `animatic.py` | `create_animatic_storyboard`, `pixelize_render_sequence`, `audit_animatic_film`, `export_cine_strip` | Storyboards, conversão Blender → pixel-perfect (Bayer 4×4 fixo) e exportação `CineScreen` |
| `customization.py` | `audit_head_strip`, `pack_head_strip_to_aseprite` | Auditoria de tiras `448×56` (escala de cinza, simetria, alfa binário) e empacotamento `.aseprite` |
| `lighting.py` | `apply_pixel_lighting`, `compose_battle_diorama` | Luzes coloridas, *rim highlight*, sombra projetada e dioramas com Bayer 4×4 |
| `detail.py` | `analyze_pixel_craft_quality`, `refine_pixel_craft` | `craft_score` (0–100), contorno seletivo (`sel-out`), relevo 3 tons e limpeza segura de L-doubles |
| `blood.py` | `generate_blood_fx`, `generate_ground_decal`, `audit_blood_fx` | 8 FX 16+ de sangue/sangramento/veneno, 4 decals 3/4, modo grayscale tintável e auditoria |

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
```

4. Rode os testes:

```powershell
uv run pytest tests/test_anatomy.py tests/test_vfx.py tests/test_fencing.py tests/test_animatic.py tests/test_customization.py tests/test_lighting.py tests/test_detail.py tests/test_blood.py
```
