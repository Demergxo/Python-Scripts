"""Diagnóstico de metadatos XGA, exclusivamente de lectura."""
from pathlib import Path
from datetime import datetime
from sqlalchemy import create_engine, text

VISTAS = ('vDocumentoslineasConsulta', 'vUbicacionesProducto', 'vLineasDocumentos')

def main():
    engine = create_engine('mssql+pyodbc://@XGA_PROD')
    salida = Path(__file__).resolve().parent / ('diagnostico_reposiciones_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.txt')
    lineas = ['Diagnóstico de reposiciones XGA — solo metadatos']
    try:
        for vista in VISTAS:
            print('Consultando ' + vista + '...')
            lineas.append('\n=== ' + vista + ' ===')
            try:
                with engine.connect() as conn:
                    resultado = conn.execute(text('SELECT TOP 0 * FROM ' + vista))
                    for columna in resultado.cursor.description:
                        nombre, tipo = columna[:2]
                        tipo = getattr(tipo, '__name__', str(tipo))
                        marca = ' [CANDIDATO]' if any(t in nombre.lower() for t in ('cant','reserv','asign','prepar','dispon','extra','caduc','fcp','vida','unidad')) else ''
                        lineas.append(f'{nombre} | {tipo}{marca}')
            except Exception as exc:
                lineas.append('ERROR: ' + str(exc))
                print('No se pudo consultar la vista; se continúa con las demás.')
    finally:
        engine.dispose()
        salida.write_text('\n'.join(lineas) + '\n', encoding='utf-8-sig')
    print('Informe generado: ' + str(salida))

if __name__ == '__main__':
    main()
