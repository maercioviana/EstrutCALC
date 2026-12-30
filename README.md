# EstrutCALC

Software livre (MIT) de cálculo estrutural para Windows, em Python (PySide6). Escrito do zero, sem código nem
recursos de nenhum programa comercial.

> **Ferramenta de apoio; o engenheiro responsável confere e assina (ART/RRT).** Os textos das normas ABNT são pagos e
> não foram lidos: leia [docs/CONFERENCIA-NORMAS.md](docs/CONFERENCIA-NORMAS.md) antes de usar em projeto. Ele lista, item
> por item, o que foi confirmado em fonte aberta, o que está escrito de memória e o que segue edição anterior (aço NBR 8800:2008
> em vez da 2024; madeira com partes da NBR 7190:1997).

**Baixar:** [instalador 0.3.0 para Windows](instalador/EstrutCALC-0.3.0-instalador.exe) (sem assinatura digital; confira o [SHA-256](instalador/SHA256.txt)) · [manual em PDF](docs/Manual_EstrutCALC.pdf)

## Lançamento (tela inicial)

O programa abre **em branco**. Dois caminhos:

1. **Importar base** (DWG ou DXF): confirme a unidade, e se preciso use *Calibrar por dois pontos* ou *Alinhar*. Camadas podem ser desligadas
   e a base esmaecida. DWG exige um conversor instalado (ODA File Converter ou CADCraft); nenhum é distribuído com o EstrutCALC.
2. **Lançar do zero**: comece pela grade de eixos, escolhendo se os números vão nos eixos verticais e as letras nos horizontais, ou o
   contrário, e informando os vãos (dá para pular e lançar sem grade).

**Eixo pelo centro das paredes:** dois cliques sobre a planta; Ortogonal (F8) ligado cria eixo vertical ou horizontal, desligado liga os dois centros
em qualquer ângulo. O **Guia passo a passo** (F1) é uma janela flutuante que conduz do arquivo novo à lista de materiais.

**Novo na 0.3.0:** pilares girados em qualquer ângulo; Esc ou botão direito devolve a seta de edição, e o duplo clique edita o elemento; aba **Vistas** com 3D,
quatro elevações e corte; **correções propostas**, aplicadas só com a sua autorização; e **edição de barras**, com aviso quando fica menos aço que o calculado
(as verificações continuam sendo as da armadura calculada). Projetos salvos na 0.3.0 podem não abrir nas versões anteriores.

Depois lance pilares, vigas (clicando os pilares em sequência) e lajes (dois cantos); copie pavimentos e ajuste cada um; **Verificar modelo**;
**Calcular (F5)**. A memória em PDF está no menu *Lançamento*, e os elementos entram na lista de materiais. Roda do mouse: zoom; botão do meio:
arrastar; F3: captura; F8: ortogonal.

Limites do lançamento: vigas paralelas a x ou y e sempre entre dois pilares; lajes retangulares com viga nas quatro bordas; pilar de pavimento
superior precisa continuar até o primeiro (sem viga de transição); sem momentos viga-pilar, vento nem γz. As normas seguem
[docs/CONFERENCIA-NORMAS.md](docs/CONFERENCIA-NORMAS.md).

As calculadoras abaixo abrem pelo menu **Cálculos avulsos**.

## O que faz

| Aba | Conteúdo |
|---|---|
| Planta / Diagramas | viga contínua de concreto armado: desenho com o mouse (apoios, cargas g/q), diagramas, flexão e cisalhamento (NBR 6118:2023), PDF |
| Laje | laje maciça retangular por análise de placa (diferenças finitas), momentos, armaduras por metro, flecha, PDF |
| Pilar | flexo-compressão oblíqua, esbeltez, 2ª ordem (pilar-padrão), armadura automática, diagrama de interação, PDF |
| Pórtico | pórtico plano regular, combinações com vento, envoltórias, dimensionamento de vigas e pilares, PDF |
| Aço | perfil I (NBR 8800): tração, compressão, flexão (FLA/FLM/FLT), cortante, flexo-compressão, flecha, PDF |
| Madeira | peça retangular (NBR 7190): tração, compressão/flambagem, flexão, cisalhamento, flecha, PDF |
| Alvenaria | parede de blocos (NBR 16868): compressão, flexo-compressão (armada, estádio III), cisalhamento, PDF |
| Fundações | sapata isolada (NBR 6122/6118): dimensionamento automático A × B × h, tensões no solo, tombamento, deslizamento, rígida (bielas) ou flexível (flexão e punção), armadura detalhada, PDF e **prancha em DXF e PDF** com planta, cortes e quadro de ferros |
| Fundações (fase 2) | abas **Sapata corrida**, **Bloco sobre estacas** (1 a 6 estacas, carga admissível da estaca informada, bielas e tirantes), **Sapata associada**, **Sapata de divisa** (com viga de equilíbrio e sapata interna) e **Radier** (Winkler pelo método das faixas, kv informado): cálculo, memória em PDF, prancha A3 em DXF/PDF e entrada na lista de materiais |
| Catálogo de perfis | aba Aço: catálogo de perfis **W** (dimensões escritas de memória: conferir) e botão que **sugere o perfil mais leve** que atende a todas as verificações |
| Pórtico por pavimento | pé-direito, altura de vigas e pilares, g, q e vento podem variar por pavimento (listas separadas por ';') |
| Serviço (ELS) e γz | viga, laje e reservatório verificam **abertura de fissuras (ELS-W)** e a flecha com **seção fissurada** (estádio II, Branson, deformação diferida); o pórtico calcula o **γz** e majora o vento por 0,95·γz quando 1,1 < γz ≤ 1,3 |
| Desenho e edição estilo CAD | aba **Desenho 2D** (linha, polilinha, retângulo, círculo, arco, texto, cota; mover, copiar, girar, escala, espelhar, deslocar, aparar, estender, matriz, explodir, juntar, canto, apagar; camadas, captura de pontos, ortogonal, janela de seleção, zoom/pan, linha de comando, desfazer/refazer, **DXF** de entrada e saída) e as **mesmas ferramentas na planta do edifício** (mover, copiar, girar 90°, espelhar, matriz, esticar, apagar sobre pilares, vigas e lajes), com ponte entre o desenho livre e o pavimento |
| Edifício | aba **Edifício**: pavimento tipo por **gerador de grade** ou **desenho com o mouse** (pilares, vigas, lajes) com tabelas editáveis; descida de cargas pavimento a pavimento com soma até a base; dimensiona todos os elementos de cada pavimento; **perspectiva isométrica** (ortogonal) colorida por aproveitamento; **fundações sugeridas** (isolada, associada, divisa, bloco sobre estacas ou radier) com dimensões; memória em PDF e lista de materiais |
| Escada e reservatório | abas **Escada** (lance reto com patamares, Blondel, flexão por metro, cisalhamento, flecha elástica) e **Reservatório** (retangular apoiado, paredes em balanço + faixas horizontais por zonas, fundo, tampa, tensão no aço em serviço no lugar do ELS-W): memória, prancha A3 DXF/PDF e lista de materiais |
| Detalhamento e materiais | menu Relatório: **pranchas A3 em DXF e PDF** de viga, pilar, laje e sapata (elevação/planta, cortes, quadro de ferros, carimbo) e **lista de materiais em PDF ou Excel** (aço por bitola com perda editável, concreto e fôrma) somando tudo o que foi calculado, inclusive o pórtico; as memórias em PDF trazem o quadro de ferros |
| 3D | cena dos módulos; IFC4 e DXF (importar/exportar); envio ao IngeTrazo pela ponte de IA |

Projetos são gravados em `.ecalc` (JSON versionado; arquivos antigos continuam abrindo).

## Executar

```bash
.venv\Scripts\python -m estrutcalc.ui.app
```

Executável: `dist\EstrutCALC\EstrutCALC.exe` (gerado por `build.ps1`, que também roda o autoteste do pacote).

## Desenvolver

```bash
.venv\Scripts\python -m pytest
```

Estrutura: `analysis/` (solvers, sem normas), `materials/` e `design/` (normas; cada verificação devolve um `Check` com fórmula,
valores e item da norma), `core/` (modelos e orquestração), `io/` (projeto, IFC, DXF), `bridge/` (IngeTrazo), `report/` (PDF), `ui/`.
Manual: `docs/manual.md` (PDF: `.venv\Scripts\python docs\gerar_manual.py`). Instalador: `instalador/estrutcalc.nsi`.
Planos e decisões: `docs/superpowers/` e `docs/ledger.md`.

## Limites conhecidos

DWG só com conversor instalado; sem leitura direta de SKP (o IngeTrazo abre SKP); pórtico regular em malha (nós e barras livres só pela API, mas pé-direito, seções, cargas e vento podem variar por pavimento); madeira: só serrada
retangular de dicotiledônea; alvenaria: sem grauteamento, abas e aberturas. Lista completa no `docs/ledger.md`.
