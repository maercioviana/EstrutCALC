# EstrutCALC 0.1 — uso básico

1. Abra `EstrutCALC.exe` (ou `python -m estrutcalc.ui.app` no ambiente de desenvolvimento).
2. No painel **Propriedades** (direita) informe vãos (separados por `;`, em metros), balanço, apoio
   inicial, seção b × h (cm), classe de agressividade, fck (MPa) e cargas g e q (kN/m).
3. Pressione **F5** (Calcular). A aba **Diagramas** mostra M, V e flecha; o painel inferior lista cada
   verificação com fórmula, valores e item da norma (NBR 6118:2023).
4. **Relatório → Gerar memória de cálculo (PDF)** cria a memória de cálculo.
5. **Arquivo → Salvar** grava o projeto em `.ecalc`. Ctrl+Z / Ctrl+Y desfazem e refazem edições.

Limites da fase 1a: viga de seção retangular com armadura simples; carga uniforme em todo o
comprimento; sem fissuração (ELS-W); sem desenho com mouse (fase 1b).
Ferramenta de apoio; o engenheiro responsável confere e assina (ART/RRT).

## Fundações: sapata isolada e prancha
Aba **Fundações**: informe Nk, momentos, horizontais, pilar, tensão admissível do solo, profundidade e materiais. Deixe A, B e h em 0
para dimensionamento automático (múltiplos de 5 cm, com o peso da sapata e do solo) ou fixe qualquer um. O cálculo classifica a sapata
em rígida (armadura pelo método das bielas) ou flexível (flexão e punção), detalha as barras N1/N2 (10 a 20 cm de espaçamento, ganchos)
e verifica solo, tombamento e deslizamento. Menu **Relatório**: memória de cálculo (PDF), **Prancha da sapata (DXF)** e **(PDF)**:
folha A3 com planta, cortes A-A e B-B, quadro de ferros e carimbo; o DXF está em mm de papel, na escala indicada no carimbo.
Os valores de norma são de memória e vêm etiquetados: confira em `docs/CONFERENCIA-NORMAS.md`.

## Escada e reservatório
Abas **Escada** (lance reto com patamares opcionais, biapoiada, por metro de largura) e **Reservatório** (retangular, apoiado no solo, com tampa);
menu **Escada e reservatório** para memória e pranchas. A escada verifica Blondel, flexão, cisalhamento e flecha elástica informativa. O reservatório
dimensiona as paredes (balanço vertical + faixas horizontais com momento de canto e tração, em três zonas de pressão), o fundo (armadura mínima, laje no
solo) e a tampa (laje apoiada). **A fissuração (ELS-W) não está implementada:** ela é substituída por um limite prático de tensão no aço em serviço
(150 MPa, editável), que deve ser conferido para a classe de agressividade e o wk exigido. Limites: reservatório apoiado (não elevado nem enterrado),
sem empuxo de terra, sem cargas de vento ou sísmicas; escada de um lance biapoiado (sem lances em L/U nem escada em balanço).

## Fundações: corrida, bloco sobre estacas, associada, divisa e radier
Cada tipo tem a sua aba (a aba **Sapata isolada** é a da fase anterior) e o menu **Fundações** gera a memória em PDF e a prancha A3 (DXF ou
PDF) de qualquer um; todos entram na **Lista de materiais**. Campos com "0 = automático" são dimensionados pelo programa (múltiplos de 5 cm).
**Bloco sobre estacas:** você informa a carga admissível de cada estaca (do projeto de fundações ou do fabricante), o diâmetro e o tipo; o
programa não calcula capacidade por SPT. **Radier:** o coeficiente de reação kv é dado seu (o padrão de 30 MN/m³ é só um exemplo). **Sapata de
divisa:** o programa dimensiona a sapata de divisa, a viga de equilíbrio e a sapata interna com o alívio informado. Limites: blocos de 1 a 6
estacas sem efeito de grupo, radier retangular com pilares em malha regular e cargas iguais, associada com dois pilares.

## Detalhamento, pranchas e lista de materiais
Depois de calcular uma viga, um pilar, uma laje, uma sapata ou um pórtico, o menu **Relatório** gera a prancha (A3, DXF ou PDF) e a
**Lista de materiais** (PDF ou Excel, à sua escolha). O programa escolhe as barras (menor massa que cobre a armadura calculada, até duas
camadas), numera as posições (N1, N2…) e monta o quadro de ferros; a lista soma aço por bitola (peso 0,00617·φ² kg/m, perda de 10 %
editável), concreto (m³) e fôrma (m²) de todos os elementos já calculados. No Excel os totais são fórmulas: ao editar um valor, a soma
recalcula. Limites desta versão: estribos de viga com espaçamento único (o do maior cortante), sem decalagem nem cortes de armadura
por diagrama, pilares sem grampos, lajes retangulares isoladas. Regras de ancoragem, ganchos e espaçamentos são de memória:
confira em `docs/CONFERENCIA-NORMAS.md`.

## Módulos (abas)
Planta/Diagramas (viga), Laje, Pilar, Pórtico, Aço, Madeira, Alvenaria, Fundações e 3D. Cada aba tem o botão de cálculo
(F5 calcula a aba ativa) e gera a memória de cálculo em PDF pelo menu Relatório. Todos os módulos citam, em cada
verificação, o item e a edição da norma; verificações marcadas "de memória" ou "formulação 2008/1997" devem ser
conferidas contra o texto oficial (ver `docs/ledger.md`).

## 3D, IFC e DXF
Aba 3D: marque os módulos e clique em "Montar cena do projeto". Exporte IFC4 (sólidos extrudados) e DXF (elevação,
planta ou malha 3D); importe IFC (perfis retangular e I) e DXF (eixos de barras, na unidade e plano escolhidos).

## IngeTrazo
Abra o IngeTrazo e ligue a ponte (aba IA da bandeja lateral → Start bridge). Na aba 3D, "Enviar cena ao IngeTrazo"
cria um grupo por elemento (prefixo "EstrutCALC - ") em um único passo de desfazer (Ctrl+Z no IngeTrazo desfaz o
envio todo; reenviar substitui os grupos anteriores do EstrutCALC). "Ler modelo" traz os grupos do IngeTrazo como
caixas envolventes. A ponte atende **um cliente por vez**: se um assistente (MCP) estiver conectado, feche-o antes.

## Descida de cargas pelo modelo do IngeTrazo (ou IFC)
1. No IngeTrazo, nomeie os **grupos ou as camadas** com `pilar`/`coluna`, `viga`, `laje`/`piso` ou `parede`/`alvenaria`/`muro`
   (a camada tem precedência; acentos e maiúsculas não importam). Grupos sem essas palavras são ignorados com aviso.
2. Ligue a ponte, e na aba 3D clique em "Ler modelo do IngeTrazo". (Um IFC importado também serve.)
3. Ajuste γ do concreto e da alvenaria, g adicional e q das lajes e clique em "Calcular descida de cargas". O painel de
   resultados mostra lajes, vigas (apoios, g e q em kN e kN/m), pilares (Ng, Nq e Nk na base de cada trecho) e o equilíbrio
   entre o total aplicado e o total que chega à base; avisos listam bordas de laje sem viga, vigas com apoios insuficientes,
   paredes e pilares sem apoio.
4. Escolha uma viga ou um pilar e envie ao módulo correspondente (cargas características equivalentes, com peso próprio; no
   pilar, Nk = g + q e momentos zerados: informe os momentos de projeto).
Método aproximado: lajes repartidas a 45°, vigas por análise 1D com apoios nos pilares e em vigas principais, geometria pela
caixa envolvente (membros prismáticos alinhados a X/Y/Z). Valores característicos; conferir antes de usar em projeto.
