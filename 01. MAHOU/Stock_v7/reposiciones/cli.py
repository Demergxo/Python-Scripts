from datetime import date, datetime
from time import perf_counter
from .consultas import cargar
from .simulador import simular
from .exportador import exportar

def pedir_fecha(etiqueta, defecto):
    while True:
        valor=input(f'{etiqueta} (DD/MM/AAAA) [{defecto:%d/%m/%Y}]: ').strip()
        if not valor: return defecto
        for fmt in ('%d/%m/%Y','%Y-%m-%d'):
            try: return datetime.strptime(valor,fmt).date()
            except ValueError: pass
        print('Fecha incorrecta. Inténtalo de nuevo.')

def ejecutar():
    print('\nREPOSICIONES DE SILO (001 → 000) — STEEL')
    inicio=pedir_fecha('Fecha inicial',date.today())
    while True:
        fin=pedir_fecha('Fecha final',inicio)
        if fin>=inicio: break
        print('La fecha final no puede ser anterior a la inicial.')
    print('MODO PILOTO: demanda teórica de ALB activos; solo stock no reservado.')
    print('ATENCIÓN: la preparación parcial no se descuenta por línea. Validar antes de trasladar.')
    t=perf_counter()
    try:
        pedidos,stock,maestro=cargar(inicio.isoformat(),fin.isoformat())
        print(f'Consultas: {perf_counter()-t:.1f} s')
        if pedidos.empty:
            print('No hay pedidos pendientes con carga en el intervalo. Revisa los contadores anteriores. No se genera un Excel vacío.')
            return
        t=perf_counter(); m,d=simular(pedidos,stock,maestro)
        print(f'Simulación: {perf_counter()-t:.1f} s')
        ruta=exportar(m,d,inicio.isoformat(),fin.isoformat())
        print(f'Palets completos a trasladar: {sum(x["Palets completos"] for x in m)}')
        print(f'Cajas pico a trasladar: {sum(x["Cajas pico"] for x in m):g}')
        print(f'Informe generado: {ruta}')
    except Exception as e:
        print(f'No se ha generado el informe. {e}')
