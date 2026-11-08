# EstrutCALC Fase 6 (madeira, NBR 7190) Implementation Plan

> Execução inline, TDD por tarefa, um commit por tarefa. Decisão do autor: **"misto etiquetado"**.

**Goal:** Verificar peça de madeira serrada/laminada de seção retangular à tração, compressão (curta e medianamente esbelta), flexão simples e oblíqua, flexo-tração/compressão, cisalhamento e flecha, com assistente de viga biapoiada, gráfico de aproveitamento e memória de cálculo em PDF.

**Edições (decisão do autor):** o que a pesquisa confirmou da **NBR 7190-1:2022** é usado como tal: kmod = kmod,1·kmod,2 (sem kmod,3), kmod = 0,70 para carga de longa duração e umidade classe 1, kM = 0,7, γg = 1,4/1,0, γq (sobrecarga) = 1,5, ψ2 = 0,3, fmd = fc0d. O restante (γw, demais kmod, estabilidade de peças medianamente esbeltas, cisalhamento, limite de flecha, classes de resistência) vem da formulação da **NBR 7190:1997, cancelada**. Toda verificação carrega no `item_norma` a edição de origem ("7190-1:2022" ou "7190:1997, cancelada; conferir 2022"); os parâmetros ficam em `PARAMETROS`, editáveis em um único lugar. As equações de estabilidade da 2022 não foram obtidas: peças com λ > 80 são reprovadas com a mensagem de que o método da 2022 é necessário.

**Architecture:** `materials/madeira.py` (classes e kmod), `design/madeira_nbr7190.py` (funções puras com `Check`s), `core/barra_madeira.py` + `core/calculo_madeira.py`, aba "Madeira".

## Global Constraints
As das fases anteriores. Seção retangular b × h; esforços de cálculo informados (ou do assistente de viga biapoiada: qd = 1,4·g + 1,5·q; flecha com g + 0,3·q e limite L/200 [1997]). fc0k, ft0k, fv0k e Ec0,m vêm da classe escolhida (dicotiledôneas C20, C30, C40, C60 da tabela de 1997) ou digitados; ft0k padrão = fc0k (conservador). γw: compressão e flexão 1,4; tração e cisalhamento 1,8 [1997]. kmod,1: permanente 0,6, longa 0,7, média 0,8, curta 0,9, instantânea 1,1; kmod,2: classes de umidade 1 e 2 = 1,0, 3 e 4 = 0,8 [1997, exceto longa duração = 0,7 confirmado em 2022]. λ ≤ 40 curta; 40 < λ ≤ 80 medianamente esbelta: ed = e1·FE/(FE − Nd), e1 = M1d/Nd + L0/300; λ > 80 fora do escopo; λ ≤ 140 limite absoluto.

## Review Focus
- Peça com λ > 80: reprova com mensagem, sem derrubar.
- Nd ≥ FE (carga acima da crítica): reprova, sem divisão por zero.
- Esforços nulos: aproveitamento 0.
- Flexão oblíqua: as duas equações com kM = 0,7.
- Dimensões inválidas: erro legível.
- Arquivo .ecalc sem madeira continua abrindo.

### Task 1: classes e kmod. ### Task 2: funções de verificação (valores à mão: C30, 10×20 cm, kmod 0,70: fc0d = 15 MPa, ft0d = 11,667 MPa, fv0d = 1,944 MPa). ### Task 3: `calcular_barra_madeira`. ### Task 4: aba "Madeira", `Projeto.barra_madeira`, F5. ### Task 5: PDF. ### Task 6: build, captura, ledger, tag `v0.7.0-fase6`.
