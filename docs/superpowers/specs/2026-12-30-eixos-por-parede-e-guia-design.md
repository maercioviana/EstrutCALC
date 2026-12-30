# Eixos pelo centro das paredes, guia flutuante, manual e instalador 0.2.0 (30/12/2026)

**Situação: aprovado pelo usuário em 30/12/2026.** Trabalho no branch `feat/eixos-por-parede-e-guia`, sem commit.

## Objetivo
Lançar eixos sobre a planta importada, pelo centro das paredes, com dois cliques (ortogonais ou em qualquer ângulo), e conduzir o usuário
do projeto novo à lista de materiais por uma janela flutuante, como no EletricaBIM.

## Abordagens
- **Escolhida:** dois cliques; o programa acha o par de faces paralelas (5 a 40 cm) em volta de cada clique. F8 decide se o eixo é ortogonal.
- Detectar todos os eixos de uma vez: descartada, móveis e esquadrias gerariam eixos falsos.
- Clicar face por face: descartada, dobra os cliques.

## Regras
- Ortogonal: o segundo clique dá a direção; o eixo passa pelo centro da primeira parede que tenha essa direção (senão, a segunda; senão, aviso).
- Livre: liga os dois centros. Sem par de faces, avisa em vez de adivinhar. Num canto, vale o cruzamento dos dois centros.
- `Eixo` ganha `direcao = "livre"` com `p1` e `p2`; projetos antigos continuam abrindo.
- Vigas continuam só em x ou y: eixo inclinado serve para locar pilares.
- Guia escrito do zero (o EletricaBIM é GPL; o EstrutCALC é MIT). O estado dos passos é lido do modelo; o que não deixa marca é marcado à mão.
- O manual em PDF vai no instalador 0.2.0; o instalador 0.1.0 é mantido.

## Fora do escopo
Vigas inclinadas no cálculo, detecção automática de todos os eixos, paredes curvas.
