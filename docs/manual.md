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

## Módulos (abas)
Planta/Diagramas (viga), Laje, Pilar, Pórtico, Aço, Madeira, Alvenaria e 3D. Cada aba tem o botão de cálculo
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
