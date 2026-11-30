import subprocess
import sys
import signal
from datetime import datetime

def hora():
    hora = datetime.now().strftime("%H:%M:%S")
    return hora


def signal_handler(sig, frame):
    print(f'\n![{hora}]Actualización cancelada.')
    sys.exit(1)
    
signal.signal(signal.SIGINT, signal_handler)

def actualizar_librerias():
    
    try:
        # Obtener la lista de paquetes instalados
        paquetes = subprocess.check_output([sys.executable, '-m', 'pip', 'freeze'])
        paquetes = paquetes.decode('utf-8').splitlines()
        paquetes = [p.split('==')[0] for p in paquetes]
        
        # Actualizar cada paquete
        for paquete in paquetes:
            print(f'[{hora()}] Actualizando {paquete}...')
            try:
                subprocess.run([sys.executable, '-m', 'pip', 'install', '--upgrade', paquete, '--no-warn-script-location'], check=True)
            except Exception as error:
                print(f"![{hora()}] Fallo en libreria: {error}")
                print(f'>[{hora()}] Continuando con la siguiente librería...')
                pass
    except Exception as e:
        print(f'![{hora()}] Error durante la actualización: {e}')
    finally:
        print(f'\n[{hora()}] ✅ Actualización de librerías finalizada.\n')

if __name__ == "__main__":
    actualizar_librerias()
