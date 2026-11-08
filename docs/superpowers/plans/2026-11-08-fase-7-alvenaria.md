# EstrutCALC Fase 7 (alvenaria estrutural, NBR 16868) Implementation Plan

> Execução inline, TDD por tarefa, um commit por tarefa.

**Goal:** Verificar parede retangular de alvenaria estrutural (blocos): compressão simples com redutor de esbeltez, flexo-compressão (não armada por tensões; armada no estádio III, com armadura calculada), cisalhamento, com estimativa de fpk a partir de fbk, gráfico de aproveitamento e memória de cálculo em PDF.

**Edições e fontes:** a NBR 16868-1:2020 é a edição vigente (partes 1 a 3). O texto da norma (paga) não foi acessado; **confirmado por um TCC aberto que a aplica (UFCG, 2023)**: fk ≈ 0,70·fpk (bloco 190 mm de altura e junta de 10 mm; 0,85·fppk pela pequena parede; 0,60·fpk para tijolos), fator 0,80 no argamassamento parcial, fd = fk/γm com γm = 2,0, flexo-compressão no estádio III (encurtamento máximo da alvenaria 0,30 %, alongamento máximo do aço 1 %, bloco retangular 0,8·x com fd, x < 0,23·d é domínio 2), largura efetiva de abas bf ≤ 6t e a tabela fbk → fpk de blocos vazados de concreto (4→3,2; 8→6,0; 12→8,4; 16→10,4 MPa). **De memória (conferir):** redutor R = 1 − (λ/40)³ com λ = hef/tef ≤ 24 (não armada), hef = h (travada) ou 2h (livre no topo), tensão de cisalhamento fvk = fvk0 + 0,5·σ ≤ limite (fvk0 e limite digitados pelo usuário). Cada `Check` etiqueta "(confirmado)" ou "(de memória; conferir)".

**Architecture:** `design/alvenaria_nbr16868.py` (funções puras), `core/parede_alvenaria.py` + `core/calculo_alvenaria.py`, aba "Alvenaria".

## Global Constraints
As das fases anteriores. Aço CA-50 (fyd = 500/1,15 MPa, Es = 210 GPa). Parede de seção retangular L × t, esforços de cálculo informados no plano da parede; sem graute na seção bruta (nível de grauteamento fora do escopo). Cobrimento/posição da armadura: d (m) informado.

## Review Focus
- λ > 24: reprova com mensagem sem derrubar.
- Flexo-compressão armada: equilíbrio de forças e de momentos satisfeitos pela solução; seção insuficiente com mensagem; N = 0.
- Não armada com tração (e > L/6): reprova pedindo armadura.
- Esforços nulos, dimensões inválidas: erro legível.
- Arquivo .ecalc sem alvenaria continua abrindo.

### Task 1: resistências e funções. ### Task 2: flexo-compressão estádio III. ### Task 3: cálculo integrado. ### Task 4: aba, projeto, F5. ### Task 5: PDF. ### Task 6: build, captura, ledger, tag `v0.8.0-fase7`.
