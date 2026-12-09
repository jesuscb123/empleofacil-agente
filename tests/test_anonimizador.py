from empleofacil.infrastructure.observabilidad.anonimizador import AnonimizadorDatosPersonales

anonimizador = AnonimizadorDatosPersonales(["Laura Pérez Gil", "Calle Ancha 12"])


def test_oculta_correos_telefonos_y_dni():
    texto = "Escríbeme a laura.perez@gmail.com o al +34 612 345 678. DNI 12345678Z."

    assert anonimizador.anonimizar(texto) == "Escríbeme a [EMAIL] o al [TELEFONO]. DNI [DNI]."


def test_oculta_terminos_privados_sin_importar_tildes_mayusculas_ni_separadores():
    texto = "LAURA PEREZ GIL vive en calle ancha 12. CV: Laura_Pérez_Gil_CV.pdf"

    assert anonimizador.anonimizar(texto) == "[DATO_PRIVADO] vive en [DATO_PRIVADO]. CV: [DATO_PRIVADO]_CV.pdf"


def test_recorre_diccionarios_y_listas_anidadas():
    datos = {"messages": [{"content": "Soy Laura Pérez Gil"}], "tokens": 42}

    assert anonimizador(data=datos) == {"messages": [{"content": "Soy [DATO_PRIVADO]"}], "tokens": 42}


def test_no_toca_numeros_que_no_son_telefonos():
    assert anonimizador.anonimizar("Entre 180 y 280 palabras, año 2026") == "Entre 180 y 280 palabras, año 2026"
