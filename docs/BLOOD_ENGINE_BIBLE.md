# Bíblia da Blood, Bleed & Poison Engine — Alikhann 16+ (Stray Byte Studios)

Direção artística e especificação técnica de violência estilizada dark-fantasy (**classificação 16+**) para o combate de Alikhann: sangue legível em escala `1×`, distinção visual clara entre **Sangramento** e **Envenenamento**, suporte nativo às cores reais de `data/actors.json` via *masters* em escala de cinza, e *decals* de piso com pool controlado.

---

## 1. Princípios Visuais (16+ Dark Fantasy)

- **Legibilidade visceral sem ruído:** contorno coagulado escuro (`#16060C` para carmesim, `#101A0E` para veneno), núcleo escuro profundo, corpo saturado e *specular* úmido — **alfa estritamente binário (`0` ou `255`)** e margem segura `≥ 2 px`.
- **Diferenciação imediata de status:**
  - **Sangramento (`sangramento`):** vermelho coagulado/carmesim em **gêiser vertical + gotas pesadas caindo** (`bleed_rupture` no estouro + `bleed_drip` durante acúmulo alto).
  - **Envenenamento (`veneno`):** verde-ácido viscoso em **respingo corrosivo + bolhas subindo e estourando** (`poison_splash` + `poison_bubbles`), combinando com o *tint* `Color(0.8, 1.15, 0.7)` já existente em `scripts/actors/ailments.gd`.
  - **Duplo Status:** `poison_blood_mix` entrelaça fios carmesim com vapor verde-veneno.

---

## 2. Catálogo Pronto (`art_src/aseprite/blood_engine/`)

### A. 8 Strips de Combate & Status (`512×64` = 8 × `64×64`, compatíveis com `FxAnim`)
| Arquivo | Efeito | Uso recomendado em Godot |
|---|---|---|
| `fx_blood_spray.png` + `.aseprite` | `arterial_spray` | Golpes leves/médios com corte/perfuração |
| `fx_blood_slash_gush.png` + `.aseprite` | `slash_gush` | Ataques pesados / combos com lâmina |
| `fx_blood_crit_exec.png` + `.aseprite` | `crit_execution` | Críticos, riposte/backstab e finalizações |
| `fx_bleed_rupture.png` + `.aseprite` | `bleed_rupture` | Estouro em `Ailments.strike("sangramento")` |
| `fx_bleed_drip_loop.png` + `.aseprite` | `bleed_drip` | Loop contínuo com acúmulo alto ou pós-hemorragia |
| `fx_poison_splash.png` + `.aseprite` | `poison_splash` | Impacto inicial de arma/projétil venenoso |
| `fx_poison_bubbles_loop.png` + `.aseprite` | `poison_bubbles` | Loop contínuo em `Ailments.tick` quando `status.has("veneno")` |
| `fx_poison_blood_mix.png` + `.aseprite` | `poison_blood_mix` | Golpe/tick simultâneo de **Sangramento + Envenenamento** |

### B. 2 Masters Grayscale Tintáveis (`R == G == B`)
- `fx_blood_spray_tint.png` + `.aseprite`
- `fx_bleed_rupture_tint.png` + `.aseprite`

No Godot, basta aplicar `modulate = a.blood_color()` para colorir automaticamente qualquer criatura de `data/actors.json`:
- Humano/Padrão: `#6b0a12` · Inimigos sombrios: `#3b1458` · Goblin/Fungo: `#4b7d48` · Abissal/Espectro: `#1d3b3c` · Osso/Cinza: `#b9b09a`.

### C. 4 Decals de Piso (`384×48` = 6 × `64×48`, perspectiva 3/4 top-down)
- `decal_blood_pool.png` + `.aseprite` — poça expandindo com borda coagulada e reflexo úmido
- `decal_blood_splatter.png` + `.aseprite` — leque direcional de respingos no chão
- `decal_blood_footprints.png` + `.aseprite` — pegadas ensanguentadas desbotando
- `decal_poison_puddle.png` + `.aseprite` — poça ácida borbulhando em loop

---

## 3. Opção de Intensidade de Violência (`Settings`) & Orçamento

| Nível | `blood_amount_mult` | Decals no piso | `max_decals` (pool circular) |
|---|---|---|---|
| `low` | `0.4×` | Desativados | `0` |
| `medium` | `1.0×` | Ativados | `20` |
| `full_16plus` | `1.75×` | Ativados | `40` |

---

## 4. Blueprint GDScript (`scripts/world/fx.gd` & `scripts/actors/ailments.gd`)

```gdscript
# scripts/world/fx.gd — Pool de decals + FX 16+ (mantenha Fx.blood retrocompatível!)
const MAX_DECALS_FULL := 40
static var _decals: Array[Sprite2D] = []

static func ground_decal(n: Node, id: String, pos: Vector2, tint: Color = Color.WHITE) -> void:
	var par := _parent(n)
	if par == null or DisplayServer.get_name() == "headless": return
	var tex := DB.tex("fx/" + id)
	if tex == null: return
	if _decals.size() >= MAX_DECALS_FULL:
		var oldest := _decals.pop_front()
		if is_instance_valid(oldest): oldest.queue_free()
	var s := Sprite2D.new()
	s.texture = tex; s.hframes = max(1, tex.get_width() / 64); s.frame = s.hframes - 1
	s.modulate = tint; s.z_index = 1
	par.add_child(s)
	s.global_position = pos.round()
	_decals.append(s)

static func bleed_rupture(a: Actor) -> void:
	anim(a, "fx_bleed_rupture_tint", a.global_position + Vector2(0, -24))
	ground_decal(a, "decal_blood_pool", a.global_position, a.blood_color())

static func poison_bubble(a: Actor) -> void:
	anim(a, "fx_poison_bubbles_loop", a.global_position + Vector2(randf_range(-8, 8), -26))
```

```gdscript
# scripts/actors/ailments.gd — Em strike() e tick():
# "sangramento": Fx.bleed_rupture(a)
# "veneno" em tick(): if randf() < dt * 2.2: Fx.poison_bubble(a)
# "veneno" em strike(): Fx.anim(a, "fx_poison_splash", a.global_position + Vector2(0, -22)); Fx.ground_decal(a, "decal_poison_puddle", a.global_position)
```

> **Nota de compatibilidade:** Os 11 arquivos originais de `assets/fx/*.png` NÃO foram modificados neste branch para preservar `test_chaos.py`. Quando for integrar na `main`, rode:
> `python -m tools.art_toolkit blood-export assets/fx`

---

## 5. Ferramentas MCP (`C:\MCP\aseprite-mcp\aseprite_mcp\tools\blood.py`)

- `generate_blood_fx(filename, effect_type, width, height, frames, duration_ms, angle_deg, intensity, tint_mode, seed, overwrite)`
- `generate_ground_decal(filename, decal_type, width, height, frames, seed, tint_mode, overwrite)`
- `audit_blood_fx(filename, expected_frames, cell_width, cell_height, check_grayscale, max_colors)`
- `animation_workflow_guide("blood")`

---

## 6. Pranchas & Comandos

- [`docs/art_reports/blood_engine_sheet.png`](art_reports/blood_engine_sheet.png)
- [`docs/art_reports/blood_combat_showcase.png`](art_reports/blood_combat_showcase.png)
- [`docs/art_reports/blood_engine_demo.gif`](art_reports/blood_engine_demo.gif)
- [`docs/art_reports/blood_engine_qa.json`](art_reports/blood_engine_qa.json)

```powershell
python -m tools.art_toolkit blood-qa
python -m tools.art_toolkit blood-export assets/fx
python -m tools.art_toolkit chaos --seed 42 --rounds 120   # 14/14 Macaquinhos do Caos
```
