# EstrutCALC Fase 4 (pórtico plano) Implementation Plan

> Execução inline, TDD por tarefa, um commit por tarefa.

**Goal:** Analisar pórtico plano de concreto armado (geometria qualquer na API; geração paramétrica de pórtico regular na interface) com cargas permanentes, variáveis e de vento, combinações, envoltórias de esforços e dimensionamento de vigas e pilares com os módulos já prontos (NBR 6118:2023).

**Architecture:** `analysis/portico2d.py` — solver matricial de pórtico plano (3 gdl por nó, elementos de barra de Euler-Bernoulli, rótulas por condensação estática, cargas distribuídas globais/locais), sem normas. Como a análise é linear, cada caso de carga é resolvido uma vez e as combinações somam resultados (mesmas estações por barra). `core/portico.py` gera o modelo regular; `core/calculo_portico.py` combina, calcula envoltórias e dimensiona. A interface ganha a aba "Pórtico".

**Spec:** seções 2, 8 (fase 4) e 11–13 do documento de projeto.

## Global Constraints
As das fases anteriores. Rigidez de análise: seção bruta com Ecs (sem redução de rigidez nem efeitos globais de 2ª ordem; o relatório avisa). Combinações ELU (NBR 8681): 1,4g + 1,4q; 1,4g + 1,4q + 1,4·0,6·w; 1,4g + 1,4w + 1,4·0,5·q; 1,0g + 1,4w; vento nos dois sentidos. ELS quase permanente g + 0,3q. Peso próprio 25 kN/m³ automático. Deslocamento lateral limite H/1700 (informativo, 13.3). Vigas: Md+ e Md− máximos e Vd máximo das envoltórias; pilares: combinação com maior armadura entre as de compressão (calcular_pilar com valores de cálculo ÷ 1,4). ψ0 e γ escritos de memória: o autor confere.

## Review Focus
- Estrutura instável (sem apoios suficientes): erro legível.
- Pórtico de um único pavimento e um único vão.
- Vento nulo e cargas nulas.
- Pilar em tração numa combinação: ignorada para dimensionar, avisada.
- Pilar com λ > 90 ou seção insuficiente não derruba o relatório.
- Arquivo .ecalc sem pórtico continua abrindo.

### Task 1: solver — testes contra coluna em balanço, viga biapoiada, pórtico simétrico analítico (qL²/18 e 5qL²/72), equilíbrio com barra inclinada, rótula.
### Task 2: casos, combinações e envoltórias.
### Task 3: gerador regular + `calcular_portico`.
### Task 4: aba Pórtico (formulário, desenho do pórtico com diagrama de momentos, seleção de combinação), `Projeto.portico`, F5.
### Task 5: `gerar_memoria_portico`.
### Task 6: build, captura, ledger, tag `v0.5.0-fase4`.
