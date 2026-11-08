# Edifício: pavimento, perspectiva isométrica, soma de pavimentos e fundações sugeridas (design)

## Intenção
Calcular em conjunto as vigas, os pilares e as lajes de um pavimento, mostrá-los em perspectiva isométrica, somar as cargas de vários
pavimentos e gerar o tipo e as dimensões das fundações, sem depender do IngeTrazo.

## Entrada da geometria (as duas formas, escolhidas pelo usuário)
1. **Gerador de grade:** vãos em x e em y (listas), seções padrão de pilar, viga e laje; gera pilares nos nós, vigas nas linhas e uma laje por painel.
2. **Desenho na planta com o mouse:** ferramentas Pilar (clique), Viga (clique em dois pilares alinhados), Laje (dois cantos), Apagar e Selecionar.
Os dois alimentam o mesmo modelo, e tabelas editáveis (pilares, vigas, lajes) permitem corrigir qualquer valor.

## Modelo
Pavimento tipo (pilares com posição e seção, vigas entre pilares alinhados com x ou y, lajes retangulares) repetido em n pavimentos de mesmo pé-direito;
o último pode ser cobertura (cargas próprias). Cargas: g adicional e q em kN/m², alvenaria linear opcional nas vigas marcadas (perímetro por padrão
no gerador). Solo: tensão admissível, opção de estacas (carga admissível informada).

## Cálculo
Descida de cargas pavimento a pavimento com o motor existente (`descer_cargas`), com as cargas de cada pavimento somadas de cima para baixo até a base de
cada pilar. Cada viga, pilar e laje de cada pavimento é dimensionado pelos módulos existentes (viga, pilar, laje: ELU, ELS-W e flecha) e fica com
status e aproveitamento. Momentos nos pilares por ligação com vigas não são considerados (momento mínimo da norma): fica registrado.

## Fundações sugeridas (por pilar, carga característica na base)
Estacas marcadas → bloco sobre estacas por pilar. Senão: sapata isolada por pilar; pilar marcado na divisa → sapata de divisa com viga de equilíbrio (com o
vizinho alinhado); sapatas que se encostam → associada (par alinhado); cobertura de sapatas > 50 % da área do pavimento ou conjuntos não alinhados →
recomenda radier (calcula quando a malha é regular). Cada fundação traz tipo, dimensões, status e entra na lista de materiais.

## Vista isométrica
Projeção ortogonal isométrica (elevação 35,264°, azimute 45°) com pilares, vigas e lajes de todos os pavimentos; cor por tipo ou por aproveitamento.

## Não objetivos
Edifícios com pavimentos diferentes entre si, vigas inclinadas, lajes não retangulares, escadas e reservatórios dentro do modelo, ligação viga-pilar com
momento, vento global e γz do edifício, interação solo-estrutura, estaqueamento detalhado (só o bloco por pilar).

## Decisões minhas (a conferir)
Pilar do pavimento: topo a 5 cm abaixo do topo das vigas e base no pavimento de baixo; alvenaria de 14 cm de espessura e altura pé-direito − h da viga sobre as
vigas marcadas; regra de 50 % de cobertura para o radier; vão de associada limitado a pilares alinhados.

## Testes
Equilíbrio: soma das reações de base = soma das cargas aplicadas (g e q) de todos os pavimentos; pilar de n pavimentos recebe n vezes a carga do pavimento
tipo; grade n×m gera os elementos esperados; desenho com mouse cria os mesmos elementos que o gerador; isométrica gera sem erro; cada tipo de fundação é
escolhido nos casos de teste; salvar e abrir o projeto preserva o edifício.
