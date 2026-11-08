# Detalhamento, pranchas e lista de materiais Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native, inline) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Viga, pilar, laje, sapata e pórtico passam a ter detalhamento (ferros), prancha DXF/PDF e quadro de ferros; o projeto ganha lista de materiais em PDF ou Excel.

**Architecture:** `core/ferro.py` (Ferro, ElementoDetalhado, quadro) e `core/prancha_base.py` (Prim e helpers de desenho, tabela, carimbo, pegos de `prancha_sapata.py`). Cada elemento tem `core/detalhe_<elemento>.py` com `detalhar_*(...) -> ElementoDetalhado` e `montar_prancha_*(elem) -> dict` (mesmo formato da sapata). Escritores genéricos: `io/dxf_prancha.py` e `report/prancha_pdf.py` (`gerar_pdf_prancha`). `core/materiais.py` soma elementos; `io/materiais_xlsx.py` (openpyxl, com fórmulas) e `report/materiais_pdf.py` leem a mesma `ListaMateriais`.

**Tech Stack:** Python 3.12, PySide6, matplotlib, reportlab, ezdxf, openpyxl (nova).

**Spec:** `docs/superpowers/specs/2026-11-08-detalhamento-e-materiais-design.md`

## Global Constraints
- SI interno; desenho em mm de papel, A3, escala escolhida; camadas `CONTORNO, ARMADURA, COTAS, TEXTOS, CARIMBO, EIXOS`.
- Peso do aço = 0,00617·φ² kg/m (φ em mm); perda padrão 10 % (editável); fôrma: viga = (b + 2h)·L, pilar = 2(b+h)·altura, laje = lx·ly, sapata = 2(A+B)·h (laterais).
- As adotada ≥ As calculada sempre; valores de norma de memória com etiqueta `ED_MEM` e registro em `docs/CONFERENCIA-NORMAS.md`/`docs/ledger.md`.
- Sem commits automáticos. Pranchas em A3 apenas.

## Review Focus
- Viga sem momento negativo / com balanço / vários vãos: ferros coerentes, nenhum comprimento negativo.
- Armadura que não cabe numa camada → duas camadas com aviso, nunca barra sobreposta; seção que não comporta → `ValueError` claro.
- Elemento não calculado ou com `ok=False` não entra silenciosamente na lista de materiais (aviso na lista).
- Soma de pesos da lista = soma dos quadros × (1 + perda); Excel com fórmulas relidas.
- Projeto `.ecalc` antigo e exportações sem elementos calculados (lista vazia) não quebram.

---

### Task 1: Base comum e lista de materiais (PDF e Excel)
**Files:** Create `estrutcalc/core/ferro.py`, `estrutcalc/core/prancha_base.py`, `estrutcalc/core/materiais.py`, `estrutcalc/io/dxf_prancha.py`, `estrutcalc/io/materiais_xlsx.py`, `estrutcalc/report/materiais_pdf.py`; Modify `estrutcalc/core/prancha_sapata.py` (usa a base), `estrutcalc/io/dxf_sapata.py`, `estrutcalc/report/prancha_pdf.py` (viram invólucros), `pyproject.toml` (+openpyxl); Test `tests/test_ferro_materiais.py`.
**Interfaces (Produces):**
- `Ferro(pos: str, bitola_mm: float, n: int, comp: float, descricao: str = "")` com `.total` (m) e `.peso` (kg).
- `ElementoDetalhado(nome: str, tipo: str, ferros: list[Ferro], concreto_m3: float, forma_m2: float, avisos: list[str])` com `.peso_aco`, `.quadro() -> list[dict]` (pos, bitola_mm, n, comp, total, peso).
- `prancha_base`: `Prim`, `PAPEIS`, `CAMADAS`, `AVISO`, `nova_prancha(papel) -> list`, `linha`, `retangulo`, `texto`, `cota_h`, `cota_v`, `quadro_ferros(prims, ferros, x, y_topo) -> float` (desenha a tabela, devolve o peso total), `carimbo(prims, W, titulo, linhas, escala, papel)`, `empacotar(prims, escala, papel, ferros) -> dict(prims, escala, papel, largura, altura, quadro_ferros, peso_total)`.
- `io.dxf_prancha.exportar_dxf_prancha(pr: dict, caminho: str)`; `report.prancha_pdf.gerar_pdf_prancha(pr: dict, caminho: str)`; os antigos `exportar_dxf_sapata`/`gerar_prancha_pdf` continuam existindo.
- `ListaMateriais(elementos: list[ElementoDetalhado], perda: float = 0.10)` com `.aco_por_bitola() -> dict[float, float]` (kg sem perda), `.aco_total()`, `.aco_total_com_perda()`, `.concreto_total()`, `.forma_total()`; `exportar_materiais_xlsx(lista, caminho)`, `gerar_materiais_pdf(lista, caminho)`.
- [ ] Testes: `test_ferro_peso` (Ferro("N1",12.5,10,2.0): total 20 m, peso 20·0,00617·12,5²), `test_quadro_elemento`, `test_lista_soma_e_perda` (dois elementos, aço por bitola, total×1,10), `test_xlsx_formulas` (openpyxl relido: células de total começam com "=SUM" e o valor calculado bate com `.aco_total_com_perda()` quando recalculado por soma manual), `test_pdf_materiais` (%PDF), `test_lista_vazia_e_aviso` (elemento com avisos aparece nos avisos da lista), e `tests/test_prancha_sapata.py` continua verde.
- [ ] Implementar (mover helpers da sapata para a base sem mudar o desenho); `pip install openpyxl` na venv e dependência no pyproject; Excel: aba "Resumo" (aço por bitola com fórmula `=SUMIF`/`=SUM`, perda e total), "Concreto e fôrma" e uma aba por elemento com o quadro de ferros e totais em fórmula.
- [ ] `pytest tests/test_ferro_materiais.py tests/test_prancha_sapata.py -q` → PASS.

### Task 2: Viga
**Files:** Create `estrutcalc/core/detalhe_viga.py`; Test `tests/test_detalhe_viga.py`.
**Interfaces:**
- Consumes: `ElementoDetalhado`, helpers da prancha base, `design.detalhe_sapata.comprimento_basico`.
- Produces: `detalhar_viga(nome, b, h, d, cobrimento, L, apoios_x: list[float], as_pos, as_neg, asw_s, fck_MPa, fyk_MPa=500.0) -> ElementoDetalhado` (N1 inferior, N2 negativas por apoio interior/engaste, N3 porta-estribos 2φ6,3, N4 estribos; `avisos` com "duas camadas" quando necessário) e `detalhar_viga_resultado(p: Projeto, r: ResultadoCalculo) -> ElementoDetalhado` (lê os `Check`s "Armadura adotada As" dos grupos de flexão e "Asw/s" do cisalhamento); `montar_prancha_viga(elem, b, h, L, apoios_x, cobrimento, fck, ...) -> dict`.
- Regras (de memória, ledger): barras N1 retas de ponta a ponta com ganchos 90° de 12φ... (comp = L − 2c + 2·12φ); N2 de cada apoio: 0,25·vão de cada lado (balanço: até a ponta − c), +10φ; estribos φt ∈ (5; 6,3; 8) o primeiro com s ≥ 7 cm e s = ⌊Asw_estribo/asw_s⌋ em 0,5 cm, s ≤ mín(0,6d; 30 cm), espaçamento ÚNICO pelo Vd máximo, comp = 2((b−2c)+(h−2c)) + 2·máx(8φt; 7 cm); N1 e N2 com menor massa, espaçamento livre ≥ máx(2 cm; φ; 1,2·19 mm), até 2 camadas.
- [ ] Testes: `test_as_adotada_cobre_calculada` (nº e bitola × área ≥ as_pos, as_neg), `test_viga_um_vao_sem_negativa` (sem N2), `test_viga_dois_vaos_com_negativa_no_apoio_central` (N2 com 0,25·vão de cada lado), `test_balanco` (N2 até a ponta), `test_estribos_espacamento` (s do exemplo calculado à mão), `test_nao_cabe_levanta` (ValueError para b minúsculo), `test_prancha_viga_dxf` (círculos no corte = barras, textos N1…N4), `test_volume_forma` (b·h·L e (b+2h)·L).
- [ ] Implementar e verificar `pytest tests/test_detalhe_viga.py -q`.

### Task 3: Pilar
**Files:** Create `estrutcalc/core/detalhe_pilar.py`; Test `tests/test_detalhe_pilar.py`.
**Interfaces:** Produces `detalhar_pilar(r: ResultadoPilarCalc, altura: float | None = None) -> ElementoDetalhado` (N1 longitudinais: `r.barras`, n e φ = `r.config`; N2 estribos φt e s lidos do `Check` "Estribos sugeridos"; altura padrão = máx(le_h, le_b); comp barra = altura + 40φ de espera; comp estribo = 2((b−2c)+(h−2c)) + 2·máx(8φt; 7 cm)); `montar_prancha_pilar(elem, r) -> dict` (seção 1:10 com estribo e barras numeradas, elevação com estribos, quadro). Pilar sem barras (não dimensionado) → `ValueError`.
- [ ] Testes: `test_pilar_referencia` (Pilar() padrão: n barras = `len(r.barras)`, volume b·h·altura, forma 2(b+h)·altura), `test_estribos_do_calculo` (φt e s iguais ao Check), `test_pilar_sem_barras_levanta`, `test_prancha_pilar_dxf` (círculos na seção = barras).
- [ ] Implementar e verificar.

### Task 4: Laje
**Files:** Modify `estrutcalc/core/calculo_laje.py` (campo `armaduras: dict = field(default_factory=dict)` em `ResultadoLajeCalc`, preenchido em `dimensionar` com chaves `x_pos`, `y_pos`, `neg_<borda>` → `(phi_mm, s_cm)`); Create `estrutcalc/core/detalhe_laje.py`; Test `tests/test_detalhe_laje.py`.
**Interfaces:** Produces `detalhar_laje(r: ResultadoLajeCalc) -> ElementoDetalhado` (N1 = armadura x positiva, barras paralelas a x, n = ⌊(ly−2c)/s⌋+1, comp = lx − 2c; N2 = y positiva idem; negativas N3.. por borda engastada: comp = 0,25·lado perpendicular + 10 cm + gancho (h − 2c), n pela borda) e `montar_prancha_laje(elem, r) -> dict` (planta de armação com todas as barras, textos "N1 φ8 c/15", quadro).
- [ ] Testes: `test_armaduras_estruturadas` (campo preenchido e igual ao Check de detalhamento), `test_laje_apoiada` (N1 e N2, sem negativas), `test_laje_engastada` (negativas), `test_as_por_metro_cobre` (área/m ≥ As adotada), `test_volume_forma`, `test_prancha_laje_dxf`.
- [ ] Implementar e verificar (suíte de laje existente continua verde).

### Task 5: Sapata e pórtico como elementos
**Files:** Create `estrutcalc/core/detalhe_portico.py`, `estrutcalc/core/elemento_sapata.py`; Modify `estrutcalc/core/calculo_portico.py` (cada dict de `resumo_vigas` ganha `b`, `h`, `L`; cada de `resumo_pilares` ganha `resultado` = `ResultadoPilarCalc` ou `None`); Test `tests/test_detalhe_portico.py`.
**Interfaces:** Produces `elemento_sapata(r: ResultadoSapata) -> ElementoDetalhado` (N1, N2 do cálculo, concreto A·B·h, forma 2(A+B)·h); `detalhar_portico(r: ResultadoPortico) -> list[ElementoDetalhado]` (vigas por `detalhar_viga` com `apoios_x = [0, L]`, pilares por `detalhar_pilar`; viga/pilar com `ok=False` viram elemento vazio com aviso).
- [ ] Testes: `test_elemento_sapata` (quadro igual ao de `montar_prancha`), `test_portico_gera_um_elemento_por_barra` (nº = vigas + pilares), `test_portico_nao_dimensionado_avisa`, e a suíte do pórtico continua verde.
- [ ] Implementar e verificar.

### Task 6: Interface, memórias e menus
**Files:** Modify `estrutcalc/ui/janela.py` (ações no menu Relatório: "Prancha da viga/pilar/laje (DXF)…", "(PDF)…", "Lista de materiais (PDF)…", "Lista de materiais (Excel)…"; `elementos_calculados()` reúne viga, pilar, laje, sapata e pórtico já calculados; perda editável por diálogo simples), `estrutcalc/report/memoria.py` (memórias de viga, laje, pilar, pórtico e sapata ganham seção "Detalhamento e quadro de ferros"); Test `tests/test_ui_detalhamento.py`.
- [ ] Testes: `test_menu_tem_listas` (ações existem), `test_materiais_dos_calculados` (calcula viga e pilar → `elementos_calculados()` tem 2), `test_exporta_xlsx_e_pdf` (arquivos criados), `test_memoria_traz_quadro` (texto "Quadro de ferros" no PDF da viga/laje/pilar), menus esperados em `test_ui_janela.py` atualizados se o título de menu mudar (não muda).
- [ ] Implementar e verificar.

### Task 7: Documentação, autoteste, build
**Files:** Modify `README.md`, `docs/manual.md`, `docs/CONFERENCIA-NORMAS.md`, `docs/ledger.md`, `estrutcalc/ui/app.py` (autoteste gera a lista de materiais em xlsx e pdf), `tests/test_autoteste.py`, `build.ps1` (se preciso, `--hidden-import openpyxl`).
- [ ] Suíte completa `pytest -q`, `ruff check --select F,E9 estrutcalc` sem novos avisos, renderizar e olhar uma prancha de viga, uma de pilar e uma de laje (PNG), reconstruir o exe com os comandos do `build.ps1` e conferir o autoteste.

## Auto-revisão
Cobertura do spec: base comum e materiais (T1), viga (T2), pilar (T3), laje (T4), pórtico e sapata (T5), memórias e UI (T6), docs/autoteste (T7). Desvio assumido: estribos da viga com espaçamento único (o spec dizia "por trecho"): ledger.
