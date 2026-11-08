# EstrutCALC Fase 3 (pilares) Implementation Plan

> Execução inline, TDD por tarefa, um commit por tarefa.

**Goal:** Dimensionar pilar retangular de concreto armado (NBR 6118:2023) sob força normal de compressão e momentos nas duas direções: esbeltez, momento mínimo, efeitos locais de 2ª ordem (pilar-padrão com curvatura aproximada), armadura calculada automaticamente (n barras × φ), diagrama de interação N–M e memória de cálculo em PDF.

**Architecture:** capacidade da seção por compatibilidade de deformações com integração por fatias (`design/secao_pilar.py`, diagrama parábola-retângulo, aço bilinear); funções puras de esbeltez e 2ª ordem (`design/pilar.py`); `core/calculo_pilar.py` orquestra e devolve `Check`s; aba "Pilar" na janela. Flexão oblíqua pela fórmula de interação linear (α = 1, conservadora) sobre as resistências em cada direção.

**Spec:** seções 2 e 8 (fase 3) e 11–13 do documento de projeto.

## Global Constraints
As das fases anteriores. Escopo: pilar retangular, seção constante, armadura simétrica por perímetro, biapoiado nas extremidades (αb = 0,6 + 0,4·MB/MA ≥ 0,4), fck 20–50 MPa (εc2 = 2‰, εcu = 3,5‰, n = 2; acima de 50 MPa o módulo recusa o cálculo até o autor conferir o diagrama da NBR 6118:2023), Nd > 0 (compressão), λ ≤ 90. γf = 1,4. Dimensão mínima 19 cm (13.2.3); λ1 = (25 + 12,5·e1/h)/αb entre 35 e 90 (15.8.2); M1d,min = Nd·(0,015 + 0,03·h) (15.8.3.3.3); 1/r = 0,005/(h·(ν+0,5)) ≤ 0,005/h (15.8.3.3.2); As,min = máx(0,15·Nd/fyd; 0,4 % Ac), As,max = 8 % Ac (17.3.5.3.1); estribo φt ≥ máx(5 mm; φl/4), s ≤ mín(20 cm; menor lado; 12·φl) (18.4.3); espaçamento livre entre barras ≥ máx(2 cm; φ; 2,3 cm). Cobrimento de pilar por classe I/II/III/IV = 2,5/3,0/4,0/5,0 cm. Valores de norma escritos de memória: o autor confere.

## Review Focus
- Nd ≤ 0, fck > 50 e dimensão < 14 cm: erro legível.
- Dimensão entre 14 e 19 cm: reprova a verificação, calcula mesmo assim.
- λ > 90: reprova com mensagem, não derruba.
- Seção insuficiente (carga alta): mensagem clara, sem exceção.
- Momento só numa direção e nas duas: armadura com as duas ≥ só com uma.
- Momentos nulos: vale o momento mínimo.
- Arquivo .ecalc sem pilar continua abrindo.

### Task 1: capacidade da seção — `momento_resistente(...)`, testes contra N0 analítico e contra bloco retangular independente.
### Task 2: `esbeltez`, `alfa_b`, `lambda1`, `m1d_min`, `momento_total_padrao` com valores à mão.
### Task 3: `calcular_pilar(Pilar)` e busca automática da armadura; testes de integração.
### Task 4: aba "Pilar", `Projeto.pilar` opcional, F5 contextual.
### Task 5: `gerar_memoria_pilar`.
### Task 6: build, captura, ledger, tag `v0.4.0-fase3`.
