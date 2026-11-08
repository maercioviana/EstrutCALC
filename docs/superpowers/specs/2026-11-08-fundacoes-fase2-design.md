# Fase 2: fundações restantes (design)

## Intenção
Completar o módulo de fundações com sapata corrida, bloco sobre estacas, sapata associada, sapata de divisa com viga de equilíbrio e
radier, cada um com cálculo, memória em PDF, prancha A3 (DXF e PDF), quadro de ferros e entrada na lista de materiais, no mesmo
padrão da sapata isolada e do detalhamento da fase 1.

## Ordem de entrega (cada item sai testado e usável)
1. Sapata corrida (parede ou fila de pilares, faixa de 1 m).
2. Bloco sobre estacas (1 a 6 estacas), com bielas e tirantes.
3. Sapata associada (2 pilares) e sapata de divisa (pilar na divisa + viga de equilíbrio).
4. Radier (placa sobre solo por molas de Winkler, diferenças finitas, reaproveitando o solver de laje).

## Objetivos
- A aba "Fundações" passa a ter o seletor de tipo habilitado para todos os tipos acima; cada tipo tem seus campos, o botão de
  cálculo, o gráfico e as verificações com `Check` e item de norma.
- **Estacas:** o usuário informa a **carga admissível de cada estaca** (kN, do projeto de fundações ou do fabricante), o diâmetro
  ou lado e o tipo (só rótulo e espaçamento mínimo: pré-moldada 2,5·φ, hélice contínua e escavada 3·φ, raiz 3·φ). Sem cálculo de
  capacidade por SPT.
- Bloco: nº de estacas e arranjo padrão (1, 2, 3 triangular, 4 quadrado, 5 e 6 retangular) definidos pela carga, esforço nas estacas
  com momentos (verificação de tração/compressão por estaca), altura pelo ângulo das bielas (45° a 55°), armadura do tirante,
  verificação de compressão no contorno do pilar e nas estacas, estribos mínimos e armadura de pele.
- Sapata corrida: largura B por metro, tensões, altura rígida/flexível, armadura principal transversal e de distribuição por metro.
- Associada: retângulo que faz coincidir o centro de cargas com o da sapata; armadura longitudinal (momento entre pilares) e transversal.
- Divisa: viga de equilíbrio (momento da excentricidade, cisalhamento, armadura detalhada pelo detalhamento de viga), com o alívio no
  pilar interno informado.
- Radier: espessura e armadura em duas direções, reação do solo e recalque por Winkler (coeficiente de reação informado).
- Pranchas e quadro de ferros para cada tipo; `elemento_*` para a lista de materiais; memórias em PDF.

## Não objetivos
Capacidade de carga do solo ou da estaca por fórmula (SPT), recalque de grupo de estacas, efeito de grupo, estacas inclinadas,
blocos com mais de 6 estacas, sapata sobre rocha, fundação em tubulão, interação solo-estrutura global.

## Contra-objetivos
Desenho diferente do cálculo; estaca recebendo carga acima da admissível sem aviso; radier calculado com Winkler sem avisar que o
coeficiente de reação é um dado informado.

## Restrições
- Padrão do projeto (`design/` puras, `core/`, `io/`, `report/`, `ui/`), SI interno, itens de norma de memória etiquetados e
  registrados em `docs/CONFERENCIA-NORMAS.md` e `docs/ledger.md`; texto das normas ABNT não acessado.
- Reaproveitar: `design/sapata.py` (tensões, estabilidade, bielas, flexão, punção), `design/detalhe_sapata.py` (barras e
  ancoragem), `core/prancha_base.py`, `core/ferro.py`, `core/detalhe_viga.py`, solver de laje.

## Decisões minhas (a conferir)
- Bielas do bloco pelo método de Blévot (Rs = Nd·(a − ap)/(8d) por direção, estaca-a-estaca com o ângulo das bielas entre 45° e 55°).
- Estacas: reação por estaca R = N/n ± M·x/Σx² (distribuição linear, bloco rígido); aviso se R acima da admissível ou se R < 0.
- Espaçamento entre estacas mínimo e distância borda do bloco ao eixo da estaca (φ/2 + 15 cm) de memória.
- Radier por Winkler com o solver de placa de `analysis/laje_fd.py` estendido com a mola; coeficiente de reação kv informado (kN/m³).
- Prancha A3, uma por elemento, como nas fases anteriores.

## O que fica para quem constrói
Layout de cada aba e prancha; nomes das posições; casos de borda (carga excêntrica grande, pilar fora do centro); organização dos
arquivos.

## Testes
Valores calculados à mão por tipo (bielas do bloco de 2, 3 e 4 estacas; tensão da corrida; centro de cargas da associada; momento da
viga de equilíbrio; radier contra solução analítica de placa sobre molas em caso simples); desenho = quadro de ferros; DXF relido;
PDF aberto; autoteste do pacote com um exemplar de cada tipo.
