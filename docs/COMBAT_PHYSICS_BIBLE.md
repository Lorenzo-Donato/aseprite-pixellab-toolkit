# Alikhann — Bíblia de Física de Combate, Gravidade, Pugilismo & Economia de Recursos (`docs/COMBAT_PHYSICS_BIBLE.md`)

Especificação técnica e biblioteca de estudos visuais para a evolução **Monster Hunter / Dark Souls / Pathfinder** do combate de Alikhann — mantendo cada arma com identidade física, centro de massa, alcance, cadência, som e risco espacial próprios.

> **Preservação de produção:** nenhum arquivo `.gd`, `data/*.json` ou sprite em `assets/` foi modificado nesta branch (`antigravity/art-toolkit-chaos`) para evitar conflito com `claude/linha-unica`. Os estudos editáveis ficam em `art_src/aseprite/combat_physics_studies/` e os relatórios em `docs/art_reports/`.

---

## 1. Referências Pesquisadas & Proveniência

### 7 vídeos de combate de faca / Kali / CQC (analisados por metadados públicos)
| ID | Autor / Título | Princípio aplicado |
|---|---|---|
| `BeSak9RbKFQ` | LARAW TV — *Knife Sparring* | Explosão de golpes curtos em sequência após encurtar distância |
| `rkHwe0anWnk` | dfac364 — *IDF vs Army Knife Fight* | Clinch e controle de braço; encadear faca com cotovelo/soco |
| `KnWtd9DfkgY` | AARES Combatives Research — *Knife Fighting Techniques* | Ângulos rápidos em linhas vitais → bônus de crítico colado (`≤ 20 px`) |
| `uL9SqvBM6qg` | Ukrainian knife fighting — *Cup 2025* | Entrada/saída explosiva, fintas e recuperação curta |
| `BDLBwpt9MbU` | Sakan Lam — *Kali Knife Sparring* | Cortes angulares alternados com mão de checagem fluindo em golpe desarmado |
| `4BDgEkK_l94` | Danilo Rossi Lajolo di Cossano — *Lajolo system* | Postura de duelo italiana, esquivas laterais e alternância corte/estocada |
| `E_pVZcIODBQ` | Kevin Lee — *Knife Defense is BS* | Pressão de faca supera guarda passiva; espaçamento/esquiva vencem bloqueio estático |

### 7 imagens de boxe enviadas pelo autor (análise biomecânica apenas — nenhuma imagem foi copiada)
- **Guarda Peek-a-Boo / fechada:** mãos protegendo queixo e costelas, tronco comprimido para encurtar distância.
- **Pivô `HEEL UP`:** a cadeia começa no pé traseiro → quadril → tronco → ombro (nunca soco só de braço).
- **6 golpes base + `slip`:** `jab`, `cross`, `lead_hook`, `rear_hook`, `uppercut`, `overhand` e esquiva lateral `slip` carregando contra-golpe.
- **Comprometimento de peso:** ombro traseiro protege o maxilar na extensão; em Alikhann, punhos/monge têm `corridor_px = 18` (zero *wall-clang*) e encadeiam com adaga CQC.

### Pranchas históricas abertas (Wikimedia Commons — `Public domain` / `CC`)
Novas categorias em `art_src/references/` e `catalog.json`: `boxing_pugilism` (`6`), `kenjutsu_katana` (`6`), `dagger_cqc_hema` (`6`) e `axe_montante_hema` (`6`) — totalizando **`90` pranchas verificadas**.

---

## 2. Física de Gravidade, Centro de Massa & Empunhadura (`combat_physics_engine.py`)

Modelo físico: `effective_lever = max(0.05, com_ratio - grip_ratio)`, `torque = m · g · r`, inércia rotacional aproximada `I` (`kg·m²`) e curva `apply_gravity_curve()` (queda na antecipação + aceleração gravitacional na descida + *lag* de acomodação).

| Perfil | Massa (kg) | CoM / Pegada | Inércia (`kg·m²`) | Corredor `44px` | Destaque |
|---|---|---|---|---|---|
| `espada_gigante` | 4.80 | 0.68 / 0.12 | **6.106** | `CLANG` | Queda pesada, *ground lag* |
| `machado_2m_cabo` | 2.45 | 0.84 / 0.15 | **2.952** | `CLANG` | Machado dinamarquês, pêndulo extremo |
| `alabarda` | 2.60 | 0.72 / 0.28 | **2.812** | `CLANG` | Haste mista estocada/corte |
| `foice` | 2.20 | 0.68 / 0.26 | **1.620** | `CLANG` | Puxada invertida |
| `montante` | 2.95 | 0.44 / 0.14 | **0.954** | `CLANG` | Varredura contínua 2M |
| `lanca` | 1.65 | 0.50 / 0.30 | **0.569** | `CLEAR` | Estocada linear em corredor |
| `maca` | 1.45 | 0.82 / 0.16 | **0.341** | `CLEAR` | Quebra de armadura |
| `machado_1m_ponta` | 1.35 | 0.80 / 0.18 | **0.300** | `CLEAR` | Ferro na ponta, alto momento |
| `espada_1m` | 1.15 | 0.38 / 0.12 | **0.100** | `CLANG` | Equilibrada 1M |
| `katana_kenjutsu` | 1.18 | 0.36 / 0.14 | **0.091** | `CLANG` | Saque *Iai* + *tenouchi* seco |
| `espada_escudo` | 1.10 | 0.38 / 0.12 | **0.087** | `CLANG` | Cobertura + contra-golpe |
| `rapieira` | 1.12 | 0.28 / 0.10 | **0.085** | `CLEAR` | *Affondo* retilíneo longo |
| **`machado_enforcado`** | 1.35 | 0.80 / **0.72** | **< 0.10** | **`CLEAR`** | Pegada próxima à cabeça (estilo soco inglês) + **gancho de perna (`axe_trip`)** |
| `adaga_cqc` | 0.45 | 0.24 / 0.14 | mínimo | `CLEAR` | **`+25%` crítico colado (`≤ 20 px`)**, cadeia rápida com punho |
| `adaga_arremesso` | 0.38 | 0.36 / 0.18 | mínimo | `CLEAR` | Opção arremessável (`throwable=True`) |
| `monge_boxe` | 0.18 | 0.15 / 0.10 | mínimo | `CLEAR` | 6 socos + `slip`, zero *wall-clang* |

---

## 3. Física de Parede (Estilo Dark Souls)

- Em `Actor._sweep()` (`scripts/actors/actor.gd`), antes de aplicar dano cheio, testar interseção da ponta/arco da arma contra a camada de colisão `1` (paredes).
- Se houver colisão em corredor estreito:
  - Disparar VFX **`fx_wall_clang`** (`art_src/aseprite/combat_physics_studies/fx_wall_clang.aseprite`).
  - Reduzir dano a `0.35×`, encerrar fase ativa e aplicar recuo `0.38 s` (*bounce*).
  - Armas lineares/CQC (`adaga_cqc`, `monge_boxe`, `machado_enforcado`, `rapieira`, `lanca`) passam limpas em `44 px`!

---

## 4. Arco e Flecha (Timing + Aljava Finita) & Magia (Slots Pathfinder)

### Auditoria Read-Only do Código Atual
- `scripts/combat/archery.gd`: **não consome flechas** (`archery_checks_ammo: false`). Possui `pull()` para visualização da corda.
- `scripts/actors/actor.gd`: **`mp.tick(dt)` regenera mana passivamente em combate** (`actor_passive_mp_tick: true`).
- `scripts/actors/weaving.gd`: **não possui slots preparados** (`weaving_has_spell_slots: false`).

### Blueprint Recomendado para o Claude (`claude/linha-unica`)
1. **Aljava finita + curva de puxada:**
   - Zonas: `snap` (`<0.35 s`, `0.60×`), `drawn` (`0.35–0.55 s`, `1.00×`), **`sweet_spot` (`0.55–0.85 s`, `1.35×` + perfuração `2`)**, `held` (`0.85–1.25 s`, `1.15×`), `overdraw` (`>1.25 s`, `0.90×` + tremor `5°`).
   - Decrementar `arrows` a cada disparo; bloquear em `0` com clique seco; permitir recuperação/reabastecimento no acampamento.
2. **Mana finita & Slots estilo Pathfinder:**
   - Preparar círculos (`circle_1: 4`, `circle_2: 2`, `circle_3: 1`) + travar `mp.tick` em combate (`passive_combat_regen = 0.0`).
   - Recuperação somente por descanso, tônico de mana ou sifão corpo a corpo.

---

## 5. Estudos Editáveis Criados no `aseprite-mcp`

Todos com **alfa binário estrito (0/255)** e margem de segurança de `2 px`, em `art_src/aseprite/combat_physics_studies/`:
- Rastros: `smear_boxing_jab`, `smear_boxing_hook`, `smear_katana_iai`, `smear_axe_choked_hook` (`.aseprite` + `.png`).
- Impactos VFX: `fx_wall_clang`, `fx_boxing_ko`, `fx_dagger_crit`, `fx_axe_trip` (`.aseprite` + `.png`).

---

## 6. Comandos CLI

```powershell
$env:PYTHONUTF8="1"
$env:PYTHONUSERBASE="C:\Users\loren\AppData\Roaming\Python"

python -m tools.art_toolkit fetch-martial-refs
python -m tools.art_toolkit combat-physics-qa
python -m tools.art_toolkit chaos --seed 42 --rounds 120
python -m unittest tools.art_toolkit.test_combat_physics tools.art_toolkit.test_animatic tools.art_toolkit.test_fencing tools.art_toolkit.test_chaos tools.art_toolkit.test_archery tools.art_toolkit.test_isok
```

Saídas visuais em `docs/art_reports/`:
- [combat_physics_sheet.png](art_reports/combat_physics_sheet.png)
- [combat_impacts_sheet.png](art_reports/combat_impacts_sheet.png)
- [combat_physics_lab.html](art_reports/combat_physics_lab.html)
- [combat_physics_qa.json](art_reports/combat_physics_qa.json)
