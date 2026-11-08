"""Campos dos formulários das fundações da fase 2 (modelo -> tela). Escalas: m -> cm = 100; N -> kN = 1e-3."""
from estrutcalc.design.fundacoes2 import TIPOS_ESTACA
from estrutcalc.ui.painel_generico import Campo

CM, KN = 100.0, 1e-3


def _solo(prof=True, atrito=False):
    c = [Campo("sigma_adm_MPa", "Tensão admissível do solo", "MPa", 0.01, 5, 3, 0.05)]
    if prof:
        c += [Campo("prof", "Profundidade de assentamento", "m", 0.3, 20, 2, 0.1),
              Campo("gamma_solo", "Peso específico do solo", "kN/m³", 10, 25, 1, 1, KN)]
    if atrito:
        c += [Campo("atrito_graus", "Ângulo de atrito (confira no laudo)", "°", 0, 50, 1),
              Campo("coesao_kPa", "Coesão (confira no laudo)", "kPa", 0, 500, 1)]
    return c


def _materiais():
    return [Campo("fck_MPa", "fck", "MPa", 20, 90, 0, 5), Campo("fyk_MPa", "fyk", "MPa", 250, 600, 0, 50),
            Campo("cobrimento", "Cobrimento", "cm", 2, 10, 1, 1, CM), Campo("gamma_f", "γf", "", 1, 2, 2, 0.05)]


CAMPOS_CORRIDA = ([Campo("nome", "Nome", texto=True), Campo("L", "Comprimento do trecho (quantidades)", "m", 0.5, 1000, 2, 1),
                   Campo("B", "Largura B (0 = automática)", "cm", 0, 1000, 0, 5, CM),
                   Campo("h", "Altura h (0 = automática)", "cm", 0, 300, 0, 5, CM),
                   Campo("ap", "Espessura da parede", "cm", 5, 200, 1, 1, CM),
                   Campo("nk", "Carga Nk (por metro)", "kN/m", 1, 1e6, 1, 10, KN),
                   Campo("mk", "Momento Mk (por metro)", "kN·m/m", -1e6, 1e6, 1, 5, KN),
                   Campo("hk", "Horizontal Hk (por metro)", "kN/m", -1e6, 1e6, 1, 5, KN)]
                  + _solo(atrito=True) + _materiais() + [Campo("pp_pct", "Peso próprio estimado (pré-dimens.)", "% de Nk", 0, 30, 1, 1, 100)])

CAMPOS_BLOCO = [Campo("nome", "Nome", texto=True), Campo("n", "Nº de estacas (0 = automático, 1 a 6)", "", 0, 6, 0, 1),
                Campo("carga_adm_estaca", "Carga admissível de cada estaca (informada)", "kN", 1, 1e6, 0, 50, KN),
                Campo("diam", "Diâmetro (ou lado) da estaca", "cm", 10, 200, 0, 5, CM),
                Campo("tipo_estaca", "Tipo de estaca", opcoes=tuple(TIPOS_ESTACA)),
                Campo("e", "Distância entre eixos (0 = mínima)", "cm", 0, 500, 0, 5, CM),
                Campo("h", "Altura do bloco (0 = automática)", "cm", 0, 300, 0, 5, CM),
                Campo("ap", "Pilar ap", "cm", 10, 300, 1, 1, CM), Campo("bp", "Pilar bp", "cm", 10, 300, 1, 1, CM),
                Campo("nk", "Normal Nk", "kN", 1, 1e7, 0, 50, KN),
                Campo("mkx", "Momento Mkx (excentr. em y)", "kN·m", -1e6, 1e6, 1, 10, KN),
                Campo("mky", "Momento Mky (excentr. em x)", "kN·m", -1e6, 1e6, 1, 10, KN)] + _materiais()

CAMPOS_ASSOCIADA = ([Campo("nome", "Nome", texto=True), Campo("n1k", "Pilar 1: Nk", "kN", 1, 1e7, 0, 50, KN),
                     Campo("n2k", "Pilar 2: Nk", "kN", 1, 1e7, 0, 50, KN),
                     Campo("ap1", "Pilar 1 ap (ao longo da sapata)", "cm", 10, 300, 1, 1, CM),
                     Campo("bp1", "Pilar 1 bp", "cm", 10, 300, 1, 1, CM), Campo("ap2", "Pilar 2 ap", "cm", 10, 300, 1, 1, CM),
                     Campo("bp2", "Pilar 2 bp", "cm", 10, 300, 1, 1, CM),
                     Campo("dist", "Distância entre eixos dos pilares", "m", 0.3, 50, 2, 0.1),
                     Campo("A", "Comprimento A (0 = automático)", "cm", 0, 3000, 0, 5, CM),
                     Campo("B", "Largura B (0 = automática)", "cm", 0, 1000, 0, 5, CM),
                     Campo("h", "Altura h (0 = automática)", "cm", 0, 300, 0, 5, CM)] + _solo() + _materiais())

CAMPOS_DIVISA = ([Campo("nome", "Nome", texto=True), Campo("n1k", "Pilar de divisa: Nk", "kN", 1, 1e7, 0, 50, KN),
                  Campo("n2k", "Pilar interno: Nk", "kN", 1, 1e7, 0, 50, KN),
                  Campo("ap1", "Pilar de divisa, dimensão perpendicular à divisa", "cm", 10, 300, 1, 1, CM),
                  Campo("bp1", "Pilar de divisa, dimensão ao longo da divisa", "cm", 10, 300, 1, 1, CM),
                  Campo("ap2", "Pilar interno ap", "cm", 10, 300, 1, 1, CM), Campo("bp2", "Pilar interno bp", "cm", 10, 300, 1, 1, CM),
                  Campo("dist", "Distância entre eixos dos pilares", "m", 0.5, 50, 2, 0.1),
                  Campo("alivio", "Alívio considerado no pilar interno (0 a 1)", "", 0, 1, 2, 0.1),
                  Campo("bv", "Largura da viga de equilíbrio", "cm", 10, 100, 0, 5, CM),
                  Campo("hv", "Altura da viga (0 = automática)", "cm", 0, 300, 0, 5, CM)] + _solo() + _materiais())

CAMPOS_RADIER = ([Campo("nome", "Nome", texto=True), Campo("nx", "Pilares em x", "", 1, 12, 0, 1), Campo("ny", "Pilares em y", "", 1, 12, 0, 1),
                  Campo("ex", "Vão entre pilares em x", "m", 0.5, 30, 2, 0.5), Campo("ey", "Vão entre pilares em y", "m", 0.5, 30, 2, 0.5),
                  Campo("bx", "Balanço em x", "m", 0, 10, 2, 0.1), Campo("by", "Balanço em y", "m", 0, 10, 2, 0.1),
                  Campo("h", "Espessura (0 = automática)", "cm", 0, 300, 0, 5, CM),
                  Campo("n_pilar", "Carga característica de cada pilar", "kN", 1, 1e7, 0, 50, KN),
                  Campo("ap", "Pilar ap", "cm", 10, 300, 1, 1, CM), Campo("bp", "Pilar bp", "cm", 10, 300, 1, 1, CM),
                  Campo("kv", "Coeficiente de reação kv (INFORMADO)", "MN/m³", 0.1, 1000, 1, 5, 1e-6),
                  Campo("sigma_adm_MPa", "Tensão admissível do solo", "MPa", 0.01, 5, 3, 0.05)] + _materiais())


CAMPOS_ESCADA = [Campo("nome", "Nome", texto=True), Campo("lx", "Projeção horizontal do lance", "m", 0.5, 30, 2, 0.1),
                 Campo("pat_i", "Patamar inicial", "m", 0, 10, 2, 0.1), Campo("pat_f", "Patamar final", "m", 0, 10, 2, 0.1),
                 Campo("espelho", "Espelho", "cm", 10, 25, 1, 0.5, CM), Campo("piso", "Piso (aproximado)", "cm", 20, 40, 1, 0.5, CM),
                 Campo("largura", "Largura da escada", "m", 0.6, 5, 2, 0.1), Campo("h", "Espessura da laje", "cm", 6, 40, 1, 1, CM),
                 Campo("g_rev", "Revestimento", "kN/m²", 0, 10, 2, 0.1, KN), Campo("q", "Carga variável q", "kN/m²", 0, 20, 2, 0.5, KN)] + _materiais()

CAMPOS_RESERVATORIO = [Campo("nome", "Nome", texto=True), Campo("lx", "Lado interno x", "m", 0.5, 30, 2, 0.1),
                       Campo("ly", "Lado interno y", "m", 0.5, 30, 2, 0.1), Campo("H", "Altura da água", "m", 0.3, 8, 2, 0.1),
                       Campo("h_parede", "Espessura das paredes", "cm", 10, 60, 0, 1, CM), Campo("h_fundo", "Espessura do fundo", "cm", 10, 60, 0, 1, CM),
                       Campo("h_tampa", "Espessura da tampa", "cm", 6, 30, 0, 1, CM),
                       Campo("q_tampa", "Carga variável na tampa", "kN/m²", 0, 10, 2, 0.5, KN),
                       Campo("g_tampa", "Revestimento da tampa", "kN/m²", 0, 5, 2, 0.1, KN),
                       Campo("sigma_adm_MPa", "Tensão admissível do solo", "MPa", 0.01, 5, 3, 0.05),
                       Campo("sigma_s_serv_MPa", "Limite de tensão no aço em serviço", "MPa", 50, 400, 0, 10),
                       Campo("wk_lim_mm", "Abertura máxima de fissuras wk (parede)", "mm", 0.05, 0.5, 2, 0.05)] + _materiais()
