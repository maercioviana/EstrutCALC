# EstrutCALC Fase 8 (3D, IFC e DXF) Implementation Plan

> Execução inline, TDD por tarefa, um commit por tarefa.

**Goal:** Uma cena 3D comum aos módulos (pilares, vigas, lajes, paredes e barras como sólidos extrudados), visualizada em 3D na janela e trocada com outros programas por IFC (IfcOpenShell) e DXF (ezdxf).

**Architecture:** `core/cena3d.py` define `Elemento3D` (eixo p0→p1 + perfil retangular ou I) e gera malhas; construtores de cena a partir do pórtico, pilar, laje, viga, barra de aço, madeira e alvenaria; `io/dxf.py` exporta elevação, planta e malha 3D e importa eixos de barras; `io/ifc.py` exporta (IFC4, sólidos extrudados) e importa os sólidos extrudados de retângulo e I; a aba "3D" desenha com matplotlib (mplot3d).

**Decisão do construtor:** visualização 3D com matplotlib em vez de PyVista/VTK (o spec previa PyVista): evita ~150 MB no executável e dependência de OpenGL em cada máquina; troca-se depois se a interatividade precisar de mais.

**Spec:** seções 2, 6 e 8 (fases 7 e 8) do documento de projeto.

## Global Constraints
As das fases anteriores. Z para cima, metros (igual ao IngeTrazo). Perfil local: x = largura, y = altura; para eixo vertical, x = X global e y = Y global; para eixo inclinado/horizontal, y aponta para cima. IFC4. DXF: camadas por categoria (PILARES, VIGAS, LAJES, PAREDES, BARRAS, EIXOS, TEXTOS), unidades escolhidas na importação (m, cm, mm). Importar DXF cria elementos lineares com seção padrão informada; importar IFC lê somente IfcRectangleProfileDef e IfcIShapeProfileDef extrudados (outros perfis são ignorados com aviso).

## Review Focus
- Elemento de comprimento zero ou perfil inválido: erro legível.
- DXF sem entidades de linha: aviso e cena vazia.
- IFC sem elementos suportados: aviso e cena vazia.
- Arquivo de entrada inexistente/corrompido: erro legível, aplicativo continua.
- Ida e volta (exportar → importar) preserva contagem, categorias, dimensões e coordenadas.

### Task 1: cena e malhas. ### Task 2: DXF. ### Task 3: IFC. ### Task 4: aba 3D e menus. ### Task 5: build, captura, ledger, tag `v0.9.0-fase8`.
