import pytest
from estrutcalc.core.edicao import (com_apoio, com_carga_distribuida, com_carga_pontual, item_em, nova_viga,
                                    sem_item, snap)


def test_snap():
    assert snap(1.1) == 1.0
    assert snap(1.13) == 1.25
    assert snap(2.0, passo=0.5) == 2.0


def test_nova_viga_tem_dois_apoios():
    v = nova_viga(5.0)
    assert v.comprimento == 5.0
    assert [(a.x, a.tipo) for a in v.apoios] == [(0.0, "articulado"), (5.0, "articulado")]


def test_nova_viga_invalida():
    with pytest.raises(ValueError):
        nova_viga(0)


def test_com_apoio_adiciona_e_nao_altera_original():
    v = nova_viga(6.0)
    v2 = com_apoio(v, 3.0, "articulado")
    assert len(v.apoios) == 2 and [a.x for a in v2.apoios] == [0.0, 3.0, 6.0]


def test_apoio_duplicado_substitui_tipo():
    v = com_apoio(nova_viga(6.0), 0.0, "engaste")
    assert len(v.apoios) == 2
    assert v.apoios[0].tipo == "engaste"


def test_apoio_fora_da_viga():
    with pytest.raises(ValueError):
        com_apoio(nova_viga(6.0), 7.0, "articulado")


def test_cargas():
    v = com_carga_pontual(nova_viga(4.0), 2.0, 20e3, "q")
    v = com_carga_distribuida(v, 3.0, 1.0, 5e3, "g")  # extremos invertidos são ordenados
    assert v.pontuais[0].P == 20e3 and v.pontuais[0].tipo == "q"
    assert (v.distribuidas[0].x0, v.distribuidas[0].x1) == (1.0, 3.0)


def test_distribuida_extensao_zero():
    with pytest.raises(ValueError):
        com_carga_distribuida(nova_viga(4.0), 2.0, 2.0, 5e3, "g")


def test_item_em_prioridade_e_remocao():
    v = com_carga_pontual(com_apoio(nova_viga(6.0), 3.0, "articulado"), 3.0, 10e3, "g")
    assert item_em(v, 3.05, 0.1) == ("pontual", 0)
    v = sem_item(v, "pontual", 0)
    assert item_em(v, 3.05, 0.1) == ("apoio", 1)
    v = sem_item(v, "apoio", 1)
    assert len(v.apoios) == 2
    assert item_em(v, 3.0, 0.1) is None


def test_item_em_distribuida():
    v = com_carga_distribuida(nova_viga(6.0), 1.0, 4.0, 5e3, "g")
    assert item_em(v, 2.5, 0.1) == ("distribuida", 0)
