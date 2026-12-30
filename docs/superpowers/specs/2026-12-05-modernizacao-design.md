# EstrutCALC: revisão e proposta de modernização (05/12/2026)

**Situação: etapas 0–3 e CADCraft como conversor aprovados e implementados. Etapas 4–6 aguardam aprovação.**

## Objetivo
Abrir o EstrutCALC em tela em branco; o usuário escolhe importar uma base (DWG/DXF) ou lançar uma estrutura simples do zero;
trazer dos programas de mesma função o que mais pesa no dia a dia. Sem copiar código ou conteúdo deles e sem inventar valores de norma.

## 1. Revisão do programa atual
O que há de bom: motor separado da interface (`analysis/`, `design/`, `core/`), cerca de 700 testes, memórias e pranchas em PDF/DXF,
descida de cargas por pavimento, fundações, IFC, motor CAD próprio e testável. Vale evoluir, não reescrever.

| # | Problema | Evidência |
|---|---|---|
| 1 | Abre com exemplos preenchidos (viga padrão, pavimento com 9 pilares) | `ui/janela.py` usa `projeto_padrao()`; `ui/painel_edificio.py` chama `gerar_grade` ao iniciar |
| 2 | Não abre DWG | README, "Limites conhecidos" |
| 3 | Importação DXF ignora a unidade do arquivo: planta em cm entra 100 vezes maior | medido: DXF declarado em cm entrou com 1998 "m" de largura |
| 4 | A tela (matplotlib) não aguenta base real: 22,5 s por redesenho com 20 mil linhas, e cada zoom/pan redesenha | medido em modo sem janela |
| 5 | A base importada só vai à aba "Desenho 2D"; não serve de fundo para lançar no Edifício | `cad/ponte.py` exige redesenhar nas camadas PILARES/VIGAS/LAJES |
| 6 | DXF: cotas, hachuras, splines e elipses são descartadas | `cad/dxf_io.py` |
| 7 | Interface organizada por calculadora (cerca de 14 abas), não por fluxo de projeto | `ui/janela.py` |
| 8 | Salvar sobrescreve o arquivo direto: falha no meio da gravação perde o projeto | `io/projeto.py::salvar` |
| 9 | Limites do edifício: pavimentos iguais, vigas ortogonais, lajes retangulares, sem momentos viga-pilar, sem vento/γz, cálculo trava a tela | `docs/ledger.md` |
| 10 | Normas: aço na NBR 8800:2008, madeira em parte 1997, muitos coeficientes de memória | `docs/CONFERENCIA-NORMAS.md` |

## 2. Programas de referência
Confirmado nas páginas consultadas hoje:
- **CYPECAD** 2026.a: NBR 8800:2024, diagramas de pressão no solo em sapatas, edição de escadas ([CYPE](https://info.cype.com/en/new-features/2026-a-version/)).
- **TQS** V26: pilares mistos, pilares-parede mais rápidos, camada de edições que sobrevive à regeneração do desenho, planta de cargas na base dos pilares ([TQS](https://www.tqs.com.br/v26/); visto pelo resumo da busca).
- **Eberick** 2026: programação visual (Nodes), telas soldadas em lajes, redistribuição conforme "Emenda 1:2026 da NBR 6118" ([AltoQi 2026-08](https://suporte.altoqi.com.br/hc/pt-br/novo-conhe%C3%A7a-a-atualiza%C3%A7%C3%A3o-2026-08-do-altoqi-eberick); visto pelo resumo da busca).

De conhecimento geral sobre Eberick, TQS, CYPECAD, ETABS, Robot e SCIA (não confirmado hoje): arquitetura DWG como fundo por pavimento;
eixos e níveis; pavimentos distintos com cópia; verificação de consistência do modelo; vista 3D do modelo; pórtico espacial com vento;
lajes por grelha ou elementos finitos; planta de formas automática.

**Atenção:** a Emenda 1:2026 da NBR 6118 não está no EstrutCALC, e eu não li o texto dela.

## 3. Abordagens
| | Como | Troca |
|---|---|---|
| **A (recomendada)** | Evoluir o app atual: nova área de lançamento com tela Qt nativa (`QGraphicsView`, já vem no PySide6), reaproveitando motor, comandos CAD e testes | resolve desempenho e fluxo sem dependência nova |
| B | Só abrir vazio, corrigir unidade e ligar DWG, mantendo matplotlib | rápido, mas inutilizável com planta de arquitetura real (item 4) |
| C | Reescrever em outra tecnologia | joga fora motor testado; sem ganho que justifique |

### Leitura de DWG
| Opção | Situação |
|---|---|
| CADCraft (`cadcraft-cli`, já instalado nesta máquina) | ida e volta DWG→DXF funcionou com o desenho de amostra dele; **não testado com DWG do AutoCAD**; licença não verificada |
| ODA File Converter (gratuito, precisa baixar) | o `ezdxf` já instalado sabe chamá-lo; **condição de uso comercial não confirmada** |
| LibreDWG (GPL) | não pesquisado a fundo; a licença complica embutir |

Recomendação: o EstrutCALC procura um conversor instalado (ODA ou CADCraft) sem embutir nenhum; sem conversor, explica como salvar em DXF.

## 4. Etapas propostas, em ordem de prioridade
| Etapa | Entrega | Pronto quando |
|---|---|---|
| 0 | Cópia de segurança em `C:\temp\EstrutCALC-backup-2026-12-05` (com `.git`) e marca no git | cópia conferida |
| 1 | **Tela em branco**: abre numa área de lançamento vazia com "Importar base" e "Lançar do zero"; calculadoras atuais passam ao menu "Cálculos avulsos" e abrem sob demanda; gravação segura; `.ecalc` antigos continuam abrindo | abre vazio; projeto antigo abre igual |
| 2 | **Base DWG/DXF**: tela nova e rápida; unidade lida do arquivo, confirmada pelo usuário e ajustável por dois pontos com a distância real; camadas ligar/desligar e esmaecer; captura nos pontos da base; mais tipos de entidade | 20 mil linhas com zoom/pan fluido (< 0,1 s); DWG real seu importado na escala certa |
| 3 | **Lançamento**: eixos e níveis; pilar, viga e laje sobre a base; propriedades por elemento; desfazer; pavimentos diferentes com copiar; verificação do modelo (viga sem apoio, laje solta, pilar que não desce) | lançar do zero um sobrado e calcular |
| 4 | **Produtividade**: criar pilares a partir de retângulos de uma camada da base; vista 3D do modelo; planta de formas e planta de cargas nos pilares (DXF/PDF); cálculo em segundo plano | pranchas conferidas |
| 5 | **Motor** (cada item com projeto próprio): vigas inclinadas e lajes poligonais; pórtico espacial com vento e γz; lajes por grelha | validado contra soluções fechadas; marcado "não verificado" até você conferir |
| 6 | Instalador para Windows (NSIS já está na máquina) | só instala com sua autorização |

**Trilha de normas** (paralela): atualizar NBR 8800:2024, NBR 7190-1:2022 e a Emenda 1:2026 da NBR 6118 depende de você fornecer os textos. Até lá os avisos ficam.

**Escopo sugerido para agora: etapas 0 a 3.** As etapas 4 a 6 voltam para aprovação depois.

## 5. Fora de escopo
Protensão, sismo, programação visual, IA de lançamento, pilares mistos, pilar-parede, nuvem.

## 6. Preciso de você
1. Aprovar as etapas (ou mudar a ordem).
2. Um DWG de arquitetura real seu para teste.
3. Dizer se posso usar o CADCraft instalado como conversor (e/ou baixar o ODA File Converter).

## Decisões deixadas a quem implementa
Nomes de menus, atalhos, formato interno do modelo com vários pavimentos (versão nova do `.ecalc` com leitura da antiga).
