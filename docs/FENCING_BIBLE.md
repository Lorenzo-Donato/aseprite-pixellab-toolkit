# Bíblia de Esgrima & Identidade de Armas — Alikhann (HEMA + Monster Hunter)

Guia técnico e artístico para diferenciar cada família de armas de Alikhann usando **HEMA (Artes Marciais Históricas Europeias)**, tratados mercenários **alemães e italianos** de domínio público e o princípio de **Monster Hunter**: cada arma deve parecer, pesar e se mover como um arquétipo único.

---

## 1. Vídeos HEMA Estudados (Referências Fornecidas pelo Autor)

| ID | Canal / Autor | Título | Princípio de combate/animação transferido |
|---|---|---|---|
| `Ol_GUYXQrwI` | Roland Warzecha (DIMICATOR) | *Spear & Shield vs Dane Axe* | Alcance de haste e estocada rápida contra alavanca pesada (*head-heavy*) do machado dinamarquês |
| `m3MIwa5AH9U` | Reythom64 | *Best Looking Longsword Exchanges \| HEMA* | Trocas de espada longa em 2 mãos, vínculo de lâminas (*Bind*), *Zornhau* e cadeia pé→quadril→ombro |
| `wiZHdVZGC6A` | Antoni Olbrychski | *HEMA Hits Compilation (Longsword, Saber, Sword&Buckler)* | Contraste imediato de ritmo e silhueta entre espada longa, sabre e espada com broquel |
| `PNZQAi1gQDw` | False Edge HEMA | *A Fierce Match (Sabre) HEMA w/ Bryan H.* | Cortes circulares (*moulinet*), falso fio ascendente (*false edge*) e recuo rápido |
| `QWqPLfp2P4k` | Atreides HEMA | *Dane axe vs sword and shield highlights* | Comprometimento corporal total no corte descendente pesado vs cobertura e contra-ataque curto |

> *Nota honesta de proveniência:* os metadados oficiais dos 5 vídeos foram consultados via oEmbed/pesquisa pública; nenhum frame de vídeo de terceiros foi copiado ou embutido no repositório.

---

## 2. Tratados Alemães e Italianos Baixados (`art_src/references/catalog.json`)

**18 pranchas de domínio público** adicionadas à biblioteca aberta (**66 pranchas totais** em 7 categorias):

### Escola Alemã (*Fechtbücher*, `fechtbuch_german` — 12 pranchas `Public domain`)
- **Hans Talhoffer** (`FGER-01` a `FGER-12`, *De Fechtbuch Talhoffer 001..012*): duelos judiciais, guardas *Vom Tag*, *Pflug*, *Ochs*, *Alber*, *Zornhut*, estocadas de vínculo e deslocamento lateral.
- Referências complementares estudadas: **Joachim Meyer** (*Gründtliche Beschreibung der Kunst des Fechtens*, 1570 — longsword, dussack, rapieira, bastão) e **Paulus Hector Mair** (*De Arte Athletica*, 1542 — alabarda, foice de guerra e armas de haste).

### Escola Italiana (`fechtbuch_italian` — 6 pranchas `Public domain`)
- **Achille Marozzo** (*Opera Nova*, 1536 — `FITA-01`, `FITA-02`): escola bolonhesa de espada e broquel, postura ativa e alternância de guarda.
- **Fiore dei Liberi** (*Flos Duellatorum*, 1409 — `FITA-04` Morgan Ms. M.383, `FITA-05` BnF Ms. Latin 11269, `FITA-06` Pisani Dossi Ms. 16r): *Posta di Donna*, *Porta di Ferro*, *Gioco Stretto* (adaga) e *Abrazare* (luta agarrada).
- **Adaga e capa** (`FITA-03`, *Hutton's dagger and cloak guard*): guarda assimétrica de 1 mão.
- Referência conceitual para rapieira: **Ridolfo Capo Ferro** (*Gran Simulacro*, 1610 — perfil lateral *terza* e afundo linear *affondo*).

---

## 3. Arquitetura Monster Hunter: 13 Famílias Únicas de Esgrima

O motor `tools/art_toolkit/fencing_engine.py` define **10 guardas HEMA** e **13 arquétipos cinemáticos** em 3D (`combo_1`, `combo_2`, `finisher`, `heavy`), inspecionáveis em [fencing_movesets_sheet.png](art_reports/fencing_movesets_sheet.png) e [fencing_lab.html](art_reports/fencing_lab.html):

| Família | Mãos | Guarda HEMA | Ação-assinatura | Tempo | Identidade visual |
|---|---|---|---|---|---|
| `espada` | 1M | `posta_di_donna` | `slash` | `medium` | Corte diagonal *Zornhau* equilibrado e retorno limpo |
| `sabre` | 1M | `guardia_sabre` | `slash` | `fast` | *Moulinet* curvo rápido e falso fio ascendente |
| `espadao` | 2M | `zornhut` | `cleave` | `heavy` | Varredura ampla com hiper-armadura e tronco inteiro |
| `rapieira` | 1M | `capo_ferro_terza` | `thrust` | `fast` | Perfil lateral, mão traseira de contrapeso e *affondo* linear |
| `katana` | 2M | `pflug` | `slash` | `fast` | Saque comprimido explodindo em corte horizontal veloz |
| `adaga` | 1M | `porta_di_ferro` | `slash` | `fast` | Alcance mínimo, corte em X e gancho curto |
| `lanca` | 2M | `pflug` | `thrust` | `medium` | Pistão linear de longo alcance em duas mãos |
| `alabarda` | 2M | `ochs` | `hybrid` | `heavy` | Estocada de ponta + varredura de machado + chop vertical |
| `machado` | 1M | `coda_longa` | `cleave` | `medium` | Peso na ponta (*head-heavy*), corte descendente quebra-escudo |
| `maca` | 1M | `porta_di_ferro` | `bash` | `medium` | Arco curto esmagador focado em postura e armadura |
| `foice` | 2M | `alber` | `hook` | `heavy` | Arco invertido de puxada que contorna guarda frontal |
| `cajado` | 2M | `alber` | `slash` | `medium` | Rotações fluídas de bastão combinando ponta e topo |
| `punho` | 1M | `porta_di_ferro` | `bash` | `fast` | Jabs curtos alternados, cruzado com quadril e gancho |

---

## 4. Achados Reais no `data/styles.json` Atual (Guia de Evolução)

O `fencing-qa` auditou o estado vivo do jogo **sem alterar arquivos de gameplay**:
- **Grupos homogeneizados em `data/styles.json`:**
  - `espada`, `adaga`, `machado`, `katana`, `maca` ainda compartilham o mesmo `map: {}` de animações.
  - `espadao`, `duas_maos`, `cajado`, `foice` ainda compartilham `great1 / great2 / greathv`.
  - `rapieira` (1M) ainda reutiliza `thrust1 / thrust2` de lança (2M) — oportunidade clara para criar o afundo 1M estilo Capo Ferro.
- **Paridade Sprite × Hitbox (`assets/held/*.png` vs `equipment.json` usando `data/held.json`):** **`0` armas sinalizadas** (`31/31` dentro da faixa coerente!).
- **Inversões peso × tempo:** **`0`**.

---

## 5. Ferramentas de Fencing QA e Uso

### `aseprite-mcp` (`aseprite_mcp/tools/fencing.py`, branch `straybyte/anatomy-coherence`)
- `generate_weapon_smear`: **10 estilos de rastro** em 3 camadas (`smear_outline`, `smear_trail`, `smear_edge`), alfa binário: `longsword`, `rapier`, `sabre`, `greatsword`, `dane_axe`, `spear`, `halberd`, `dagger`, `scythe`, `mace`.
- `audit_attack_motion`: valida alfa binário, cores, *edge bleed*, dissipação final e linearidade do centroide (estocada linear vs corte em arco).
- `create_fencing_pose_sheet`: cria `.aseprite` editável com 6 fases marcadas (`guard`, `anticipation`, `strike`, `impact`, `follow_through`, `recovery`).
- `animation_workflow_guide("fencing")`.

### Alikhann Art Toolkit
```powershell
python -m tools.art_toolkit fetch-fechtbuch     # Baixa pranchas alemãs e italianas abertas
python -m tools.art_toolkit fencing-qa          # Roda os 8 checks HEMA + gera 10 smears + 5 templates + sheets + HTML
python -m tools.art_toolkit chaos --seed 42 --rounds 120   # Inclui o Chaos Monkey #7 (fencing_qa)
```

### Estudos e Relatórios Gerados
- `art_src/aseprite/fencing_studies/`: **10 smears editáveis** (`.aseprite` + `.png`) + **5 templates de pose** (`longsword`, `rapier`, `sabre`, `dane_axe`, `halberd`).
- [fencing_movesets_sheet.png](art_reports/fencing_movesets_sheet.png) · [fencing_smears_sheet.png](art_reports/fencing_smears_sheet.png) · [fencing_lab.html](art_reports/fencing_lab.html) · [fencing_qa_report.md](art_reports/fencing_qa_report.md)
