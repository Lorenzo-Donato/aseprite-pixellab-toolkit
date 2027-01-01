# Stray Byte Studios | Aseprite & PixelLab Toolkit

Toolkit de engenharia de pixel art, animação, anatomia, iluminação, VFX, combate, cabelo, cavalaria, clima, cenário, cutscenes, feras/dragões e refinamento *nitpick* da **Stray Byte Studios** (atualizado de Alikhann `antigravity/art-toolkit-chaos` @ `04d3f1e7` + extensões `aseprite-mcp` @ `8108b05`).

> Os executáveis externos (Aseprite CLI, Blender 5.3, `uv`), credenciais PixelLab e assets/dados do jogo (`assets/`, `art_src/`, `data/`, `builds/`) ficam fora deste repositório.

## Módulos em `tools/art_toolkit/`

- **Núcleo & QA:** `cli.py`, `qa_engine.py`, `anatomy_engine.py`, `equipment_engine.py`, `animation_engine.py`, `palette_engine.py`, `pixellab_analyzer.py`, `aseprite_cli.py`, `preview_lab.py`, `png_io.py`, `refine_sprites.py`, `roll_specks.py`.
- **Proporções & Referências:** `proportions.py` (arquétipos humanos + ancestralidades + anões heroicos Warcraft/LOTR + escala Monk MST-01..10) e `reference_library.py` (coleta estritamente `Public domain` / `CC` na Wikimedia Commons via `categorymembers`).
- **VFX & Partículas:** `vfx_engine.py` (auditoria de folhas FX, limpeza alfa binário e diagnóstico de simetria).
- **Esgrima HEMA & Física de Combate:** `fencing_engine.py` (10 guardas HEMA, 13 arquétipos) e `combat_physics_engine.py` (gravidade/inércia de armas, machado enforcado, boxe/pugilismo, *wall-clang*, arco/aljava e slots de magia).
- **Animatic & Blender 5.3:** `animatic_engine.py` + `blender_acting_rig.py` (ponte headless Blender → Aseprite MCP pixel-perfect).
- **Customização & Arena do Caos:** `customization_engine.py` (9 espécies M/F, rostos, cabelos, acessórios e frills Kobold em escala de cinza) e `chaos_arena_engine.py` (duelos combinatórios + estudo de luz/sombra).
- **Overhaul Anão (Warcraft / LOTR):** `dwarf_craft_engine.py` (corpos heroicos M/F 8-dir, 8 barbas monumentais tintáveis, 8 rostos carrancudos e acabamento via `detail.refine_pixel_craft`).
- **Blood, Bleed & Poison Engine 16+:** `blood_engine.py` (8 FX de sangue/sangramento/veneno, 2 masters grayscale tintáveis, 4 decals de piso 3/4, showcase e GIF animado).
- **Hair QA & 3D Multi-Strand Hair Engine:** `hair_engine.py` (revisão de cabelos existentes + 10 cortes complexos 3D com volume direcional, fios e brilho anisotrópico em 8 direções).
- **Cavalry, Mounts & Stables (8 direções reais):** `cavalry_engine.py` (6 montarias incluindo `strider_avian` `PROTOTYPE`, 5 cavaleiros multi-espécie ancorados pela pelve, 5 props de estábulo, projeção `SE/SW ≠ NE/NW`, espelho exato `NW/W/SW` e GIF 360°).
- **Weather, Particles & Lightning Engine:** `weather_engine.py` (10 partículas ambientais com **neve fofa multi-escala & nevasca em pó Bayer 4×4 sem riscos de granizo**, 5 eventos de raio em 3 fases com telégrafo, 5 overlays toroidais e loop-exatos, showcase de 6 biomas com relevo de neve orgânico em Grapia e GIF animado).
- **Environment, Flora, Crops, Produce & Enterable Mountains:** `environment_engine.py` (8 árvores de pomar/bioma, 8 lavouras e cestas, 15 ícones `28×28` de frutas/legumes/alimentos e 5 montanhas/escarpas incluindo 3 cavernas/minas entráveis multi-box com corredor caminhável).
- **Nitpick Engine v2 & 4 Hero Landmarks:** `nitpick_refinement_engine.py` (loop automatizado de diagnóstico → refinamento quantizado `sel-out` → limpeza de órfãos/ciano → aprovação, 4 marcos heroicos: `arvore_cerejeira_zarvia`, `forja_ana`, `barraca_colheita`, `portal_ruina_montanha`, e showcase cross-engine com GIF épico).
- **Narrative Poses & Pixel-Art Cutscene QA Engine:** `cutscene_pose_engine.py` (12 poses narrativas 3D em 8 direções × 5 espécies anatômicas, 4 planos `320×180` nativos do `CineScreen`, auditoria em 8 pilares com `cutscene_score`, zona segura de legenda `y=151`, Regra dos 180°, linha de olhar e reel GIF).
- **Dragon & Great Beast Engine (`160×160` / ~128 px):** `dragon_engine.py` (8 arquétipos ocidentais e orientais — `western_dragon`, `wyvern`, `drake`, `lindworm`, `amphiptere`, `long_chinese` 5 garras, `ryu_japanese` 3 garras, `yong_korean` 4 garras — 8 padrões procedurais × 8 temas, 4 animações com baforadas Bayer 4×4, 30 referências abertas Wikimedia Commons e comparativo 1:1).
- **21 Macaquinhos do Caos (`chaos_monkey.py`):** `rig_morphology`, `equipment_composition`, `skin_contrast`, `reference_pipeline`, `aseprite_engine`, `vfx_particles`, `fencing_qa`, `animatic_engine`, `combat_physics`, `customization_qa`, `chaos_arena_lighting`, `dwarf_craft_qa`, `pixel_craft_detail`, `blood_bleed_poison_qa`, `hair_qa_strands`, `cavalry_mounts_stables_qa`, `weather_particles_qa`, `environment_scenery_qa`, `nitpick_feedback_loop_qa`, `cutscene_pose_qa`, `dragon_great_beast_qa`.
- **Rig & PixelLab:** `tools/rig/rig.py`, `tools/pixellab/pl.py`, `tools/pixellab/anim.py`.

## Extensões `aseprite-mcp` (`mcp_extensions/`)

Inclui os **14 módulos autorais** desenvolvidos sobre `diivi/aseprite-mcp` (`anatomy.py`, `vfx.py`, `fencing.py`, `animatic.py`, `customization.py`, `lighting.py`, `detail.py`, `blood.py`, `hair.py`, `cavalry.py`, `weather.py`, `environment.py`, `cutscene.py`, `dragon.py`, além de `guide.py`), seus 14 arquivos `pytest` e instruções de registro em [`mcp_extensions/README.md`](mcp_extensions/README.md).

## Bíblias Técnicas (`docs/`)

- [`docs/ART_BIBLE.md`](docs/ART_BIBLE.md)
- [`docs/FENCING_BIBLE.md`](docs/FENCING_BIBLE.md)
- [`docs/ANIMATIC_BIBLE.md`](docs/ANIMATIC_BIBLE.md)
- [`docs/COMBAT_PHYSICS_BIBLE.md`](docs/COMBAT_PHYSICS_BIBLE.md)
- [`docs/CUSTOMIZATION_BIBLE.md`](docs/CUSTOMIZATION_BIBLE.md)
- [`docs/DWARF_CRAFT_BIBLE.md`](docs/DWARF_CRAFT_BIBLE.md)
- [`docs/BLOOD_ENGINE_BIBLE.md`](docs/BLOOD_ENGINE_BIBLE.md)
- [`docs/HAIR_CRAFT_BIBLE.md`](docs/HAIR_CRAFT_BIBLE.md)
- [`docs/CAVALRY_STABLES_BIBLE.md`](docs/CAVALRY_STABLES_BIBLE.md)
- [`docs/WEATHER_PARTICLES_BIBLE.md`](docs/WEATHER_PARTICLES_BIBLE.md)
- [`docs/ENVIRONMENT_SCENERY_BIBLE.md`](docs/ENVIRONMENT_SCENERY_BIBLE.md)
- [`docs/NITPICK_REFINEMENT_BIBLE.md`](docs/NITPICK_REFINEMENT_BIBLE.md)
- [`docs/CUTSCENE_POSE_QA_BIBLE.md`](docs/CUTSCENE_POSE_QA_BIBLE.md)
- [`docs/DRAGON_ENGINE_BIBLE.md`](docs/DRAGON_ENGINE_BIBLE.md)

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
python -m tools.art_toolkit hair-qa
python -m tools.art_toolkit cavalry-qa
python -m tools.art_toolkit weather-qa
python -m tools.art_toolkit weather-export
python -m tools.art_toolkit environment-qa
python -m tools.art_toolkit environment-export
python -m tools.art_toolkit nitpick-qa
python -m tools.art_toolkit cutscene-qa
python -m tools.art_toolkit fetch-dragon-refs
python -m tools.art_toolkit dragon-qa
python -m tools.art_toolkit customization-export assets/characters/head
```

## Uso local e testes

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tools/art_toolkit -t . -v
```

Os testes de integração que dependem do jogo completo verificam `project.godot` e são pulados automaticamente quando o toolkit roda de forma standalone.

O cliente `tools/pixellab/pl.py` usa `PIXELLAB_API` e `PIXELLAB_TOKEN` do ambiente. Gerações externas podem consumir créditos.
