# Sapata isolada: cálculo e prancha (design)

## Intenção
Dar ao EstrutCALC o primeiro módulo de fundações: uma aba "Fundações" que dimensiona e verifica a **sapata isolada**
de concreto armado sob um pilar e gera a **prancha de projeto** (DXF para o AutoCAD e PDF). É o primeiro passo de um
módulo maior; sapata corrida, associada, de divisa e bloco sobre estacas ficam para fases seguintes e a estrutura deve
permitir somá-los sem refazer.

## Objetivos
- Entrada: Nk, Mk (x e y), Hk (x e y) do pilar; dimensões do pilar; tensão admissível do solo; profundidade de
  assentamento; fck, aço, cobrimento; peso específico do solo.
- Pré-dimensionamento automático de A × B (quadrada ou retangular, em múltiplos de 5 cm) e altura h; o usuário pode
  fixar qualquer dimensão.
- Verificações: tensões no solo (com excentricidade, contato parcial), tombamento, deslizamento, classificação rígida/flexível,
  cisalhamento/punção, armadura nas duas direções com detalhamento (bitola, espaçamento, ancoragem).
- Cada verificação devolve um `Check` com fórmula, valores e item da norma, como nos outros módulos.
- Saídas: gráfico na aba, memória de cálculo em PDF, prancha em DXF e PDF, gravação no `.ecalc`.
- Ler as reações de base da descida de cargas / pórtico para preencher as cargas sem redigitar (se couber sem inflar o escopo).

## Não objetivos
Sapata corrida, associada, de divisa/viga de equilíbrio, bloco sobre estacas, radier, recalque, capacidade de carga do
solo por fórmula (a tensão admissível é dado de entrada), sapata sobre rocha, sapata de pilar de aço (chumbadores).

## Contra-objetivos (seria fracasso mesmo funcionando)
Resultado sem item de norma rastreável; valor de norma escrito de memória sem etiqueta; prancha que não confere com o
cálculo (armadura do desenho diferente da calculada).

## Restrições
- Mesmo padrão dos módulos existentes: `core/` (modelo e orquestração), `design/` (norma, funções puras), `ui/` (aba),
  `report/` (PDF), `io/` (DXF), testes em `tests/`. Python 3.12, PySide6, matplotlib, reportlab, ezdxf (já dependências).
- Unidades internas SI (m, N, N·m). Textos das normas ABNT não lidos: o que for de memória entra etiquetado em
  `docs/CONFERENCIA-NORMAS.md` e `docs/ledger.md`, como nas fases anteriores.
- Ferramenta de apoio; o engenheiro confere e assina.

## Decisões minhas (a conferir)
- Sapata **rígida** se h ≥ (a − ap)/3 em cada direção; flexível caso contrário (NBR 6118, item de sapatas).
- Rígida: armadura pelo **método das bielas** (As = Rs/fyd, Rs = Nd(a − ap)/(8d)); verificação da compressão da biela no
  contorno do pilar. Flexível: flexão na seção de referência a 0,15·ap da face do pilar e **punção** no contorno C'.
  Fórmulas e coeficientes de memória; etiquetados.
- Tensões no solo por distribuição linear; se a excentricidade sair do núcleo central, contato parcial triangular.
  Peso próprio da sapata e do solo sobre ela somados a Nk.
- Cargas de entrada características; majoração por γf = 1,4 para o concreto, editável. Deslizamento com ângulo de atrito/coesão
  informados (padrão de exemplo, a conferir).
- Ancoragem das barras com comprimento básico da NBR 6118 (aderência por fbd), gancho quando faltar comprimento.
- Prancha: planta (pilar, sapata, cotas, eixos), cortes nas duas direções, armadura detalhada (posições N1, N2…),
  quadro de ferros com peso, carimbo, folha A3 por padrão, escala escolhida pelo tamanho da sapata. DXF em camadas
  (contorno, armadura, cotas, texto, carimbo) em metros ou centímetros conforme padrão do `io/dxf.py`. PDF pelo mesmo
  desenho (matplotlib), para DXF e PDF conferirem entre si.
- Aba "Fundações" ao lado de Alvenaria, com seletor de tipo (só "Sapata isolada" habilitada nesta fase).

## O que fica para quem constrói
Layout exato da aba e do carimbo; organização interna dos arquivos; casos de borda (excentricidade grande, solo fraco);
formato das mensagens de erro; escolha da bitola/espaçamento (da menor área que atende, em passos comerciais).

## Testes
Valores calculados à mão para um caso padrão (ex.: Nk 800 kN, pilar 30×30, σadm 0,25 MPa) por verificação; casos de
excentricidade, h insuficiente e punção; DXF relido com ezdxf conferindo camadas, contagem de barras e quadro de ferros;
PDF gerado e aberto; cada barra do desenho igual à do cálculo.
