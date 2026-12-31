# Stray Byte Studios | Aseprite & PixelLab Toolkit

Toolkit de engenharia de pixel art, animação, anatomia, iluminação, VFX e combate da **Stray Byte Studios** (atualizado de Alikhann `antigravity/art-toolkit-chaos` @ `80d9fef` + extensões `aseprite-mcp` @ `52a51d2`).

> Os executáveis externos (Aseprite CLI, Blender 5.3, `uv`), credenciais PixelLab e assets/dados do jogo (`assets/`, `art_src/`, `data/`, `builds/`) ficam fora deste repositório.

## Módulos em `tools/art_toolkit/`

- **Núcleo & QA:** `cli.py`, `qa_engine.py`, `anatomy_engine.py`, `equipment_engine.py`, `animation_engine.py`, `palette_engine.py`, `pixellab_analyzer.py`, `aseprite_cli.py`, `preview_lab.py`, `png_io.py`, `refine_sprites.py`, `roll_specks.py`.
- **Proporções & Referências:** `proportions.py` (arquétipos humanos + ancestralidades + anões heroicos Warcraft/LOTR + escala Monk MST-01..10) e `reference_library.py` (coleta estritamente `Public domain` / `CC` na Wikimedia Commons).
- **VFX & Partículas:** `vfx_engine.py` (auditoria de folhas FX, limpeza alfa binário e diagnóstico de simetria).
- **Esgrima HEMA & Física de Combate:** `fencing_engine.py` (10 guardas HEMA, 13 arquétipos) e `combat_physics_engine.py` (gravidade/inércia de armas, machado enforcado, boxe/pugilismo, *wall-clang*, arco/aljava e slots de magia).
- **Animatic & Blender 5.3:** `animatic_engine.py` + `blender_acting_rig.py` (ponte headless Blender → Aseprite MCP pixel-perfect).
- **Customização & Arena do Caos:** `customization_engine.py` (9 espécies M/F, rostos, cabelos, acessórios e frills Kobold em escala de cinza) e `chaos_arena_engine.py` (duelos combinatórios + estudo de luz/sombra).
- **Overhaul Anão (Warcraft / LOTR):** `dwarf_craft_engine.py` (corpos heroicos M/F 8-dir, 8 barbas monumentais tintáveis, 8 rostos carrancudos e acabamento via `detail.refine_pixel_craft`).
- **Blood, Bleed & Poison Engine 16+:** `blood_engine.py` (8 FX de sangue/sangramento/veneno, 2 masters grayscale tintáveis, 4 decals de piso 3/4, showcase e GIF animado).
- **14 Macaquinhos do Caos (`chaos_monkey.py`):** `rig_morphology`, `equipment_composition`, `skin_contrast`, `reference_pipeline`, `aseprite_engine`, `vfx_particles`, `fencing_qa`, `animatic_engine`, `combat_physics`, `customization_qa`, `chaos_arena_lighting`, `dwarf_craft_qa`, `pixel_craft_detail`, `blood_bleed_poison_qa`.
- **Rig & PixelLab:** `tools/rig/rig.py`, `tools/pixellab/pl.py`, `tools/pixellab/anim.py`.

## Extensões `aseprite-mcp` (`mcp_extensions/`)

Inclui os **8 módulos autorais** desenvolvidos sobre `diivi/aseprite-mcp` (`anatomy.py`, `vfx.py`, `fencing.py`, `animatic.py`, `customization.py`, `lighting.py`, `detail.py`, `blood.py`), seus 8 arquivos `pytest` e instruções de registro em [`mcp_extensions/README.md`](mcp_extensions/README.md).

## Bíblias Técnicas (`docs/`)

- [`docs/ART_BIBLE.md`](docs/ART_BIBLE.md)
- [`docs/FENCING_BIBLE.md`](docs/FENCING_BIBLE.md)
- [`docs/ANIMATIC_BIBLE.md`](docs/ANIMATIC_BIBLE.md)
- [`docs/COMBAT_PHYSICS_BIBLE.md`](docs/COMBAT_PHYSICS_BIBLE.md)
- [`docs/CUSTOMIZATION_BIBLE.md`](docs/CUSTOMIZATION_BIBLE.md)
- [`docs/DWARF_CRAFT_BIBLE.md`](docs/DWARF_CRAFT_BIBLE.md)
- [`docs/BLOOD_ENGINE_BIBLE.md`](docs/BLOOD_ENGINE_BIBLE.md)

## Comandos Principais

```powershell
python -m tools.art_toolkit report
python -m tools.art_toolkit chaos --seed 42 --rounds 120
python -m tools.art_toolkit fencing-qa
python -m tools.art_toolkit animatic-qa
python -m tools.art_toolkit combat-physics-qa
python -m tools.art_toolkit customization-qa
python -m tools.art_toolkit chaos-arena
python -m tools.art_toolkit dwarf-craft-qa
python -m tools.art_toolkit blood-qa
python -m tools.art_toolkit blood-export assets/fx
python -m tools.art_toolkit customization-export assets/characters/head
```

## Uso local e testes

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tools/art_toolkit -t . -v
```

Os testes de integração que dependem do jogo completo verificam `project.godot` e são pulados automaticamente quando o toolkit roda de forma standalone.

O cliente `tools/pixellab/pl.py` usa `PIXELLAB_API` e `PIXELLAB_TOKEN` do ambiente. Gerações externas podem consumir créditos.
