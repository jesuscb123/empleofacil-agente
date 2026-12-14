from dataclasses import replace

from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from dobles import OFERTA


def test_recuerda_las_ofertas_por_identificador():
    registro = RegistroOfertas()

    registro.recordar([OFERTA])

    assert registro.obtener("ef-001") == OFERTA
    assert registro.obtener("otra") is None


def test_una_busqueda_nueva_actualiza_la_oferta_ya_recordada():
    registro = RegistroOfertas()
    registro.recordar([OFERTA])

    registro.recordar([replace(OFERTA, titulo="Backend Mid")])

    assert registro.obtener("ef-001").titulo == "Backend Mid"
