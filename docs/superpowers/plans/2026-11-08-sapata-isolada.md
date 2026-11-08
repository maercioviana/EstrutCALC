# Sapata isolada Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aba "Fundações" que dimensiona e verifica sapata isolada de concreto armado e gera memória PDF e prancha (DXF + PDF).

**Architecture:** `design/sapata.py` (funções puras de norma, SI) → `core/calculo_sapata.py` (orquestra, devolve `ResultadoSapata` com `Check`s e armadura detalhada) → `core/prancha_sapata.py` (lista neutra de primitivas 2D, uma só fonte) → `io/dxf_sapata.py` (ezdxf) e `report/prancha_pdf.py` (matplotlib) leem a mesma lista; assim DXF e PDF conferem com o cálculo. UI em `ui/painel_fundacoes.py`.

**Tech Stack:** Python 3.12, PySide6, numpy, matplotlib, reportlab, ezdxf, pytest (já no projeto).

**Spec:** `docs/superpowers/specs/2026-11-08-sapata-isolada-design.md`

## Global Constraints
- SI interno (m, N, N·m, Pa); conversões em `estrutcalc/core/units.py`. UI em kN, cm, MPa.
- Cada verificação é um `estrutcalc.design.check.Check`; item de norma com etiqueta `ED_CONF` (confirmado) ou `ED_MEM` (de memória; conferir), como em `design/alvenaria_nbr16868.py`.
- Fórmulas de memória (bielas, 0,15·ap, punção, ancoragem) entram em `docs/CONFERENCIA-NORMAS.md` e `docs/ledger.md`.
- Dimensões de A, B, h em múltiplos de 5 cm; folha A3 por padrão; escala escolhida pela sapata (1:20, 1:25, 1:50).
- Fora de escopo: sapata corrida/associada/divisa, estacas, radier, recalque, capacidade de carga por fórmula.
- Sem commits automáticos: só commitar se o autor pedir.

## Review Focus
- Momento grande: excentricidade fora do núcleo central → contato parcial, sem divisão por zero; e e ≥ A/2 → erro claro.
- Carga zero (Nk = 0) ou negativa (tração) → `ValueError` com mensagem em português.
- h informado menor que o necessário para rígida → classificada flexível e verificada por punção, sem travar.
- Pilar maior que a sapata (ap ≥ A) → `ValueError`.
- Barras do DXF/PDF = barras do cálculo (bitola, quantidade, espaçamento, comprimento) e arquivo `.ecalc` antigo (sem `sapata`) abre.

## Caso de referência (usado nos testes)
Nk = 800 kN, Mk = 0, Hk = 0, pilar 30×30 cm, σadm = 0,25 MPa, fck 25 MPa, CA-50, cobrimento 4 cm, γf = 1,4, peso próprio = 5 % de Nk.
A_nec = 1,05·800e3/0,25e6 = 3,36 m² → quadrada 1,85 × 1,85 m. Rígida: h ≥ (1,85−0,30)/3 = 0,517 → h = 0,55 m; d = h − c − 0,01 = 0,50 m.
Nd = 1120 kN; Rs = Nd(a − ap)/(8d) = 1120e3·1,55/4,0 = 434 kN; As = Rs/(500e6/1,15) = 9,98 cm² por direção.

---

### Task 1: Modelo e tensões no solo

**Files:**
- Create: `estrutcalc/core/sapata.py`, `estrutcalc/design/sapata.py`
- Test: `tests/test_sapata_design.py`

**Interfaces:**
- Produces: `@dataclass Sapata(nome="S1", A=0.0, B=0.0, h=0.0, ap=0.30, bp=0.30, nk=800e3, mkx=0.0, mky=0.0, hkx=0.0, hky=0.0, sigma_adm_MPa=0.25, prof=1.5, gamma_solo=18e3, fck_MPa=25.0, fyk_MPa=500.0, cobrimento=0.04, gamma_f=1.4, pp_pct=0.05, atrito_graus=25.0, coesao_kPa=0.0)` (A, B, h = 0 → automáticos).
- Produces: `design.sapata.tensoes_solo(N, Mx, My, A, B) -> dict` com `sigma_max`, `sigma_min`, `ex`, `ey`, `parcial: bool`, `area_comprimida`; levanta `ValueError` se `|e| ≥ lado/2`.
- Produces: `area_necessaria(nk, pp_pct, sigma_adm) -> float` e `arredondar_5cm(x) -> float` (para cima).
- Produces: `tombamento(N, Mx, A) -> float` (fator γ = Mestab/Mtomb) e `deslizamento(N, H, phi_graus, c, A, B) -> float`.

- [ ] **Step 1: Testes** `test_area_necessaria_referencia` (3,36 m²), `test_arredondar_5cm` (1,833 → 1,85), `test_tensoes_centrada` (σ = N/(A·B) com N = 840 kN, 1,85² → 0,2454 MPa, `parcial` falso), `test_tensoes_excentrica_trapezio` (Mx = 100 kN·m), `test_contato_parcial` (e > A/6, σmax pela distribuição triangular 2N/(3·b·(A/2−e))), `test_excentricidade_fora` (ValueError), `test_tombamento_e_deslizamento` com valores calculados à mão.
- [ ] **Step 2:** `pytest tests/test_sapata_design.py -q` → FAIL (módulo inexistente).
- [ ] **Step 3: Implementar** as funções acima em `design/sapata.py` e o dataclass em `core/sapata.py`; etiquetar `ED_MEM`.
- [ ] **Step 4:** mesmo comando → PASS.

### Task 2: Concreto armado da sapata (rigidez, bielas, flexão, punção)

**Files:**
- Modify: `estrutcalc/design/sapata.py`
- Test: `tests/test_sapata_concreto.py`

**Interfaces:**
- Consumes: `fcd`, `fyd` (de `estrutcalc.materials.concreto`/`aco`; ler assinaturas lá antes).
- Produces: `altura_minima_rigida(a, ap) -> float` = (a−ap)/3; `e_rigida(h, a, ap) -> bool`.
- Produces: `armadura_bielas(nd, a, ap, d, fyd) -> dict(rs, as_nec)` (m²); `biela_compressao(nd, ap, bp, d, a, b, fcd) -> dict(tensao, limite, util)` (limite 0,27·αv2·fcd, αv2 = 1−fck/250).
- Produces: `armadura_flexao(sigma_med_d, a, ap, b, d, fcd, fyd) -> dict(md, as_nec, as_min)` (flexível, seção a 0,15·ap da face; As,min = 0,15 % b·h).
- Produces: `puncao(nd, sigma_d_med, ap, bp, d, fck, rho) -> dict(tau_sd, tau_rd1, tau_rd2, util)` (contorno C' a 2d).

- [ ] **Step 1: Testes** pelo caso de referência: `altura_minima_rigida(1.85, .30) ≈ 0.5167`, `armadura_bielas` → Rs ≈ 434 kN e As ≈ 9,98 cm²; casos de flexão e punção calculados à mão e escritos como constantes no teste com o cálculo em comentário.
- [ ] **Step 2:** `pytest tests/test_sapata_concreto.py -q` → FAIL.
- [ ] **Step 3: Implementar** as quatro funções; tudo `ED_MEM`.
- [ ] **Step 4:** → PASS.

### Task 3: Orquestração, pré-dimensionamento e detalhamento

**Files:**
- Create: `estrutcalc/core/calculo_sapata.py`, `estrutcalc/design/detalhe_sapata.py`
- Test: `tests/test_calculo_sapata.py`, `tests/test_detalhe_sapata.py`

**Interfaces:**
- Consumes: Tasks 1 e 2.
- Produces: `design.detalhe_sapata.detalhar(as_nec, lado, cobrimento) -> dict(bitola_mm, n, espac, comp_barra, gancho, comp_ancoragem)`: menor área que atende com bitolas comerciais 8, 10, 12.5, 16, 20 mm, espaçamento 10–20 cm, ancoragem por `fbd` (ED_MEM), gancho se faltar espaço.
- Produces: `@dataclass ResultadoSapata(sapata, A, B, h, d, rigida, tensoes, armadura_x, armadura_y, utilizacao, checks_por_grupo)` com `.ok`; `calcular_sapata(s: Sapata) -> ResultadoSapata`.
- Regra: A, B, h = 0 viram automáticos (quadrada; B = A salvo momento dominante num eixo; h = maior das duas alturas mínimas, 5 cm acima); valores informados são respeitados. Grupos de checks: "Dimensões", "Solo", "Estabilidade", "Rigidez", "Armadura x", "Armadura y", "Punção/biela".

- [ ] **Step 1: Testes** `test_referencia` (A = B = 1,85, h = 0,55, rígida, As ≈ 9,98 cm², `ok`), `test_dimensoes_informadas_respeitadas`, `test_h_insuficiente_vira_flexivel_e_pune`, `test_ap_maior_que_sapata` (ValueError), `test_nk_zero` (ValueError), `test_detalhar_9_98cm2` (barras que cobrem 9,98 cm², espaçamento ≤ 20 cm), `test_momento_grande_contato_parcial`.
- [ ] **Step 2:** `pytest tests/test_calculo_sapata.py tests/test_detalhe_sapata.py -q` → FAIL.
- [ ] **Step 3: Implementar** `detalhar` e `calcular_sapata` (modelo da `calcular_parede` em `core/calculo_alvenaria.py`: grupos de `Check`, `utilizacao` dict para `desenhar_utilizacao`).
- [ ] **Step 4:** → PASS.

### Task 4: Prancha: lista de primitivas, DXF e PDF

**Files:**
- Create: `estrutcalc/core/prancha_sapata.py`, `estrutcalc/io/dxf_sapata.py`, `estrutcalc/report/prancha_pdf.py`
- Test: `tests/test_prancha_sapata.py`

**Interfaces:**
- Consumes: `ResultadoSapata`.
- Produces: `@dataclass Prim(tipo: str, camada: str, pts: list[tuple[float,float]], texto: str = "", altura: float = 0.0)` (`tipo` ∈ "linha", "polilinha", "circulo", "texto"; coordenadas em metros do papel/desenho); `montar_prancha(r: ResultadoSapata, papel="A3", escala=None) -> dict(prims=list[Prim], escala=int, papel=str, quadro_ferros=list[dict], peso_total=float)`.
- Camadas: `CONTORNO`, `ARMADURA`, `COTAS`, `TEXTOS`, `CARIMBO`, `EIXOS`.
- Produces: `exportar_dxf_sapata(r, caminho, papel="A3", escala=None)` e `gerar_prancha_pdf(r, caminho, papel="A3", escala=None)`; ambos chamam `montar_prancha`.
- Conteúdo: planta (sapata, pilar tracejado, cotas, eixos), corte A-A e B-B (altura, cobrimento, armadura posições N1/N2), detalhe das barras com gancho, quadro de ferros (posição, bitola, n, comprimento, total, peso kg/m = 0,00617·φ²), carimbo (nome, escala, data, "conferir; engenheiro assina").

- [ ] **Step 1: Testes** `test_prancha_barras_conferem` (quadro: n e bitola de N1/N2 = `armadura_x/y` do cálculo); `test_peso_do_quadro` (Σ n·comp·0,00617·φ² em mm); `test_dxf_reaberto` (ezdxf.readfile: camadas existem, contagem de círculos de barras no corte = n, textos N1/N2); `test_pdf_gerado` (arquivo > 0 B e começa com `%PDF`); `test_escala_escolhida` (sapata 1,85 → 1:25).
- [ ] **Step 2:** `pytest tests/test_prancha_sapata.py -q` → FAIL.
- [ ] **Step 3: Implementar** as três peças; PDF com matplotlib `Figure` em A3 (`savefig` em PDF), sem duplicar geometria.
- [ ] **Step 4:** → PASS.

### Task 5: Memória de cálculo em PDF

**Files:**
- Modify: `estrutcalc/report/memoria.py`
- Test: `tests/test_memoria.py` (acrescentar)

**Interfaces:**
- Produces: `gerar_memoria_sapata(calculo: ResultadoSapata, caminho_pdf: str) -> None`, seguindo `gerar_memoria_alvenaria` (dados, hipóteses e aviso de normas de memória, figura planta+corte, veredito, verificações).

- [ ] **Step 1: Teste** `test_memoria_sapata_gera_pdf` (arquivo existe, cabeçalho `%PDF`, caso de referência).
- [ ] **Step 2:** `pytest tests/test_memoria.py -q -k sapata` → FAIL. **Step 3:** implementar. **Step 4:** PASS.

### Task 6: Aba Fundações e projeto `.ecalc`

**Files:**
- Create: `estrutcalc/ui/painel_fundacoes.py`
- Modify: `estrutcalc/ui/janela.py` (aba, ações de menu "Memória da sapata (PDF)…", "Prancha da sapata (DXF)…", "Prancha da sapata (PDF)…", `calcular_sapata_ui`, `salvar_projeto`/`abrir_projeto`/novo), `estrutcalc/io/projeto.py` (campo `sapata: dict | None = None`, lido com `dados.get("sapata")`)
- Test: `tests/test_painel_fundacoes.py`, `tests/test_projeto.py` (acrescentar)

**Interfaces:**
- Produces: `PainelFundacoes` com `ler() -> Sapata`, `escrever(Sapata)`, `para_dict()`, `de_dict(dict)`, `desenhar(ResultadoSapata | None)`, sinal `calcular_pedido`; seletor de tipo com só "Sapata isolada" habilitada. Gráfico: planta com pilar, mapa de tensões e barra de aproveitamento (`desenhar_utilizacao`).

- [ ] **Step 1: Testes** `test_ler_escrever_ida_e_volta`, `test_calcular_desenha_sem_erro` (offscreen, Qt `QT_QPA_PLATFORM=offscreen` como nos painéis existentes), `test_projeto_antigo_sem_sapata_abre`, `test_projeto_grava_sapata`.
- [ ] **Step 2:** `pytest tests/test_painel_fundacoes.py tests/test_projeto.py -q` → FAIL. **Step 3:** implementar painel e integração (modelo: `painel_alvenaria.py` e as linhas `alvenaria` em `janela.py`). **Step 4:** PASS e `pytest -q` completo sem regressão.

### Task 7: Documentação, autoteste e build

**Files:**
- Modify: `README.md` (linha "Fundações"), `docs/CONFERENCIA-NORMAS.md`, `docs/ledger.md` (fase e rulings), `docs/manual.md`, o autoteste do pacote (ver `tests/test_autoteste.py` e `--autoteste` em `ui/app.py`) para incluir cálculo + DXF + PDF da sapata.
- Test: `tests/test_autoteste.py`

- [ ] **Step 1:** estender o teste do autoteste para exigir a sapata → FAIL. **Step 2:** implementar. **Step 3:** `.venv\Scripts\python -m pytest -q` e `ruff check --select F,E9 estrutcalc` limpos. **Step 4:** abrir a aba com `python -m estrutcalc.ui.app`, calcular o caso de referência, gerar DXF e PDF e conferir visualmente; só então rodar `build.ps1`.

## Auto-revisão
Cobertura do spec: entradas/automático (T1,T3), solo/estabilidade (T1), rígida/flexível, bielas, punção, armadura (T2,T3), gráfico/PDF/prancha (T4–T6), `.ecalc` (T6), etiquetas de norma (T7). Leitura das reações da descida de cargas fica adiada (marcado "se couber" no spec) e vai ao ledger como pendência.
