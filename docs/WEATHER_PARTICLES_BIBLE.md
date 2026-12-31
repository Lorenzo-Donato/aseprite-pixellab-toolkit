# Bíblia de Clima, Partículas e Eventos Naturais — Alikhann

Documentação técnica e artística do pipeline de clima, partículas ambientais, tempestades, raios e eventos naturais de Alikhann (Godot 4.7.2 + `aseprite-mcp` + `tools/art_toolkit`).

## 1. Diretrizes de Pixel Art (Alikhann)

- **Alfa estritamente binário (`0` ou `255`):** nenhuma gota, neve, raio ou neblina usa semitransparência na textura. Isso mantém a nitidez em `TEXTURE_FILTER_NEAREST` e `GL Compatibility`.
- **Neblina e bruma com dithering Bayer 4×4:** `wx_fog_wisp` e `wx_overlay_fog` usam dithering ordenado para evitar ruído borrado e preservar a paleta escura de Alikhann.
- **Overlays toroidais e loop-exatos:** os 5 overlays (`rain`, `storm`, `snow`, `blizzard`, `fog`) fecham sem costura tanto no espaço (`x % w`, `y % h`) quanto no tempo (deslocamento inteiro múltiplo do tile por ciclo).
- **Código semântico de cor:** ciano/turquesa (`#389EB0`–`#E4FFFF`) é reservado para mana e resíduos da Cascata Arcana (`wx_arcane_mote`, `wx_lightning_arcane`). Chuva comum e tempestades usam azuis ardósia (`#263856`–`#E6F4FF`).
- **Raios em 3 fases legíveis:** `f0–1` telégrafo (faíscas no chão + líder descendente), `f2–3` impacto pleno + galhos + anel de choque 3/4 (`ry = 0.50 × rx`), `f4` re-descarga, `f5–7` dissipação e cratera carbonizada (`wx_lightning_scorch`).
- **Neve vs. Granizo:** flocos e rajadas de neve usam rampa branca/azul-gelo luminosa (`#8CA8CC`–`#FFFFFF`, sempre `B > G`, sem contorno/sombra cinza escura) e formas multi-escala fofas (ponto macio, puff 2×2, estrela `+` 3×3 e cristal rendado 5×5). Nevascas (`wx_blizzard_gust`, `wx_overlay_blizzard`) usam **lufadas de pó de neve em dithering Bayer 4×4 + flocos rodopiantes** — nunca riscos diagonais retos que se leem como granizo ou saraiva.

## 2. Mapeamento por Bioma e Cânone (`docs/CANON.md` rev. 2)

| Região / Tema | Estado canônico | Preset padrão | Pool de eventos |
|---|---|---|---|
| Trov (`trove`) | Cidades-irmãs `CANON`; ruas/layout `PROTOTYPE` | `clear` | `clear`, `drizzle`, `rain`, `storm`, `fog` |
| Estrada Velha / Campos (`mata`) | `PROTOTYPE` | `wind_leaves` | `wind_leaves`, `drizzle`, `rain`, `storm`, `fog` |
| Capela Afogada (`chapel`) | `PROTOTYPE` | `arcane_mist` | `arcane_mist`, `fog` |
| Esgotos (`sewer`) | `PROTOTYPE` | `sewer_drips` | `sewer_drips` |
| Interiores (`casa`) | `PROTOTYPE` | `clear` | `clear` (eventos externos bloqueados) |
| Grapia (neve/nevasca) | Nome/floresta de pinheiros `CANON` | `snow` / `blizzard` | Showcase & presets prontos |
| Zárvia (areia/raio dourado) | Leste afronipônico `CANON` | `sandstorm` | Showcase & presets prontos |
| Ilhas Vulcânicas (brasas/cinzas) | Lido no mapa | `ash_embers` | Showcase & presets prontos |

## 3. Catálogo de Assets (20 `.png` + 20 `.aseprite`)

### Partículas (`art_src/aseprite/weather_pack/particles/`)
- `wx_rain_drop` (32×32, 6f, loop)
- `wx_rain_splash` (32×32, 6f, anel 3/4)
- `wx_snow_flake` (32×32, 6f, loop)
- `wx_blizzard_gust` (48×32, 6f)
- `wx_wind_gust` (64×32, 8f)
- `wx_leaf_fall` (32×32, 8f, loop)
- `wx_fog_wisp` (64×48, 8f, Bayer 4×4, loop)
- `wx_ember_ash` (32×32, 8f, loop)
- `wx_arcane_mote` (32×32, 8f, ciano mana, loop)
- `wx_sand_gust` (48×32, 6f)

### Raios (`art_src/aseprite/weather_pack/lightning/`)
- `wx_lightning_strike` (64×128, 8f, `storm_blue`)
- `wx_lightning_fork` (64×128, 8f, `storm_blue`)
- `wx_lightning_arcane` (64×128, 8f, `arcane_tempest`)
- `wx_lightning_scorch` (64×48, 6f, decalque 3/4)
- `wx_lightning_sheet_arc` (96×64, 6f, descarga de nuvem)

### Overlays tileáveis (`art_src/aseprite/weather_pack/overlays/`)
- `wx_overlay_rain` (64×64, 6f)
- `wx_overlay_storm` (64×64, 6f)
- `wx_overlay_snow` (64×64, 6f)
- `wx_overlay_blizzard` (64×64, 6f)
- `wx_overlay_fog` (64×64, 6f, Bayer 4×4)

## 4. API `aseprite-mcp` (`aseprite_mcp/tools/weather.py`)

- `generate_weather_particle_strip(...)`
- `generate_lightning_event(...)`
- `generate_weather_tile_overlay(...)`
- `compose_weather_scene(...)`
- `audit_weather_fx(...)`
- Guia contextual: `animation_workflow_guide("weather")`

## 5. CLI do Toolkit (`tools/art_toolkit`)

```powershell
python -m tools.art_toolkit weather-qa
python -m tools.art_toolkit weather-export
python -m tools.art_toolkit chaos --seed 42 --rounds 120
```

Validação automatizada: **Macaquinho #17 (`weather_particles_qa`)** testa os 10 tipos de partícula, 4 variantes de raio, 5 overlays tileáveis, exportação `.aseprite`, injeção de falhas (alfa quebrado, sangria de borda e descontinuidade de loop), integridade de `data/weather.json` e todos os 20 PNGs em `assets/weather/`.

## 6. Integração no Motor Godot 4.7.2

- **Dados:** `data/weather.json` (12 presets, 5 temas, zero texto de UI).
- **Nó:** `scripts/world/weather_fx.gd` (`class_name WeatherFx extends Node2D`), montado por `LevelChunk.build(to)` sem aumentar o acoplamento de `level.gd`.
- **Acessibilidade:** o flash de raio multiplica `Settings.get_f("flash")` e o tremor respeita `Settings.get_f("shake")` via `Fx.shake()`.
- **Interiores:** `set_weather("storm")` retorna `false` em `casa`, `chapel` e `sewer` sem `force=true`.
- **Testes:** `tests/suites/clima.gd`.
