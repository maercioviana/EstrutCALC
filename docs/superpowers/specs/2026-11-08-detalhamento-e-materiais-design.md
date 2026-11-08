# Fase 1: detalhamento, pranchas e lista de materiais (design)

## Intenção
Hoje só a sapata gera prancha. Viga, laje, pilar e pórtico calculam a armadura mas entregam só a memória em PDF. Esta fase dá
a eles o detalhamento (barras escolhidas), a prancha em DXF e PDF, o quadro de ferros e uma lista de materiais do projeto
inteiro, gerada em PDF **ou** Excel à escolha do usuário. É o passo que mais aproxima o programa de um projeto entregável.

## Objetivos
- Base comum de detalhamento: `Ferro` (posição, bitola, quantidade, comprimento unitário com ganchos/ancoragem, peso),
  quadro de ferros, e o desenho 2D (`Prim`, DXF e PDF) generalizados a partir do que a sapata já faz.
- Viga: barras longitudinais, porta-estribos, estribos (bitola, espaçamento por trecho, ganchos), ancoragem nos apoios;
  prancha com elevação, corte da seção e quadro de ferros.
- Pilar: estribos (espaçamento, ganchos) sobre as barras já calculadas; seção e elevação.
- Laje: malha inferior e superior por direção, negativa sobre os apoios; planta de armação.
- Pórtico: detalhamento de cada viga e pilar do resumo, reaproveitando viga e pilar (entra por último).
- Lista de materiais do projeto: concreto (m³), fôrma (m²), aço por bitola (kg, com perda editável, padrão 10 %), por
  elemento e total. Saída em **PDF e em Excel (.xlsx)**, o usuário escolhe no menu; os dois leem os mesmos números.
- A memória de cálculo em PDF de cada módulo passa a incluir o detalhamento e o quadro de ferros.

## Não objetivos
Fundações restantes, escadas, reservatórios, fissuração/ELS-W, γz, DWG, orçamento com preços, cortes e hachuras
sofisticadas, protensão, projeto de fôrmas completo (só a área de fôrma para a lista).

## Contra-objetivos
Desenho com barra diferente da calculada ou do quadro de ferros; lista de materiais que não bate com a soma dos quadros;
quantidade de aço menor que a calculada (As adotada sempre ≥ As necessária).

## Restrições
- Padrão do projeto (`core/`, `design/`, `io/`, `report/`, `ui/`), SI interno, `Check` com item de norma; valores de norma
  de memória etiquetados e registrados em `docs/CONFERENCIA-NORMAS.md` e `docs/ledger.md`.
- Excel exige uma biblioteca nova (openpyxl) em `pyproject.toml` e no empacotamento; o `build.ps1` roda o autoteste.
- Cada elemento é entregue, testado e usável sozinho (ordem: base comum + lista de materiais, viga, pilar, laje, pórtico).

## Decisões minhas (a conferir)
- Comprimentos de ancoragem e de ganchos pela NBR 6118 de memória (lb = φ/4·fyd/fbd, α1 = 0,7 com gancho), como na sapata;
  espaçamentos mínimos e máximos de memória.
- Escolha de barras: menor massa que cobre As com bitolas comerciais e espaçamentos viáveis (mesmo critério de `detalhar`).
- Peso do aço = 0,00617·φ² kg/m; perda padrão 10 % (editável); fôrma = área de contato (vigas: laterais + fundo; lajes:
  fundo; pilares: 4 faces), sem desconto de interseções.
- Excel com uma aba por elemento (quadro de ferros), uma aba "Resumo" por bitola e uma de "Concreto e fôrma", com fórmulas
  somando as linhas (não só valores).
- Pranchas A3 por padrão, mm de papel, como na sapata; uma prancha por elemento (pórtico: uma por barra).

## O que fica para quem constrói
Layout de cada prancha; nomes de posição (N1, N2…) por elemento; tratamento de balanços e trechos com momento negativo
na viga; casos de borda (viga de um vão, laje com bordas livres).

## Testes
Quadro de ferros = barras do cálculo e do desenho (contagem por posição, DXF relido); As adotada ≥ As calculada em todos os
exemplos dos módulos; soma dos pesos da lista de materiais = soma dos quadros × (1 + perda); `.xlsx` relido com openpyxl
conferindo as fórmulas e os totais; PDF aberto; autoteste do pacote inclui a lista de materiais nos dois formatos.
