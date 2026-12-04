
import subprocess
import sys
import signal
import json

from datetime import datetime
from pathlib import Path
from time import strftime

# ============================================================
# CONFIGURACIÓN
# ============================================================

FILES_BACKUP = Path(__file__).resolve().parent / "backup_librerias"

EXCLUDE = {"pip"}

updated = []
failed = []

# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def hora():
    hora = datetime.now().strftime("%H:%M:%S")
    return hora

def ejecutar_pip(argumentos: list[str], capture: bool = False):
    return subprocess.run(
        [sys.executable, "-m", "pip", *argumentos],
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    # comando = [sys.executable, "-m", "pip", args]

    # if capture:
    #     return subprocess.run(
    #         comando,
    #         capture_output=True,
    #         text=True,
    #         encoding="utf-8",
    #         errors="replace",
    #         check=True
    #     )

    # return subprocess.run(
    #     comando,
    #     check=True
    # )

# ============================================================
# CANCELACIÓN
# ============================================================

def signal_handler(sig, frame):
    print(f'\n![{hora}]Actualización cancelada.')
    sys.exit(1)
    
signal.signal(signal.SIGINT, signal_handler)

# ============================================================
# COPIA DE SEGURIDAD
# ============================================================

def guardar_backup():

    FILES_BACKUP.mkdir(parents=True, exist_ok=True)

    fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
    archivo = FILES_BACKUP / f"librerias_{fecha}.txt"

    print(f"\n[{hora()}] ➡️ Guardando versiones actuales...")

    result = ejecutar_pip(["freeze"], capture=True)

    archivo.write_text(result.stdout, encoding="utf-8")

    print(f"[{hora()}] ➡️ Backup guardado en: ")
    print(f"    ✅ {archivo}")

# ============================================================
# CONSULTAR LIBRERÍAS DESACTUALIZADAS
# ============================================================

def obtener_desactualizadas():

    print(f"\n[{hora()}] ☣️ Buscando librerias desactualizadas.")

    result = ejecutar_pip(["list", "--outdated", "--format=json"], capture=True)

    library_outdated = json.loads(result.stdout)

    library_outdated = [paquete for paquete in library_outdated if paquete["name"].lower() not in EXCLUDE]

    return library_outdated

# ============================================================
# MOSTRAR RESUMEN
# ============================================================

def mostrar_resumen():

    print("\n" + "=" * 60)
    print("RESUMEN DE ACTUALIZACIÓN")
    print("=" * 60)

    print(f"✅ Actualizadas correctamente:  {len(updated)}")
    print(f"❌ Actualizadas fallidas:  {len(failed)}")

    if updated:
        print("\nLIBRERIAS ACTUALIZADAS: ")
        
        for paquete in updated:
            print(f"  ✅ {paquete}")

    if failed:

        print("\nLIBRERÍAS CON ERRORES:")

        for paquete in failed:
            print(f"  ❌ {paquete}")

    print("=" * 60)

# ============================================================
# ACTUALIZACIÓN PRINCIPAL
# ============================================================

def actualizar_librerias():

    print("\n" + "=" * 60)
    print("ACTUALIZADOR DE LIBRERÍAS PYTHON")
    print("=" * 60)

    print(f"[{hora()}] Python utilizado:")
    print(f"    {sys.executable}")

    try:

        # ----------------------------------------------------
        # 1. CONSULTAR ACTUALIZACIONES
        # ----------------------------------------------------

        paquetes = obtener_desactualizadas()

        if not paquetes:

            print(f"\n[{hora()}] ✅ Todas las librerías están actualizadas.")
            return

        print(f"\n[{hora()}] Se encontraron {len(paquetes)} actualizaciones.\n")

        for paquete in paquetes:

            nombre = paquete["name"]
            actual = paquete["version"]
            nueva = paquete["latest_version"]

            print(f"  {nombre}: {actual} -> {nueva}")

        # ----------------------------------------------------
        # 2. GUARDAR BACKUP
        # ----------------------------------------------------

        guardar_backup()

        # ----------------------------------------------------
        # 3. ACTUALIZAR LIBRERÍAS
        # ----------------------------------------------------

        print("\n" + "=" * 60)
        print("INICIANDO ACTUALIZACIONES")
        print("=" * 60)

        total = len(paquetes)

        for indice, paquete in enumerate(paquetes, start=1):

            nombre = paquete["name"]
            actual = paquete["version"]
            nueva = paquete["latest_version"]

            print(
                f"\n[{hora()}] [{indice}/{total}] "
                f"Actualizando {nombre} ({actual} -> {nueva})..."
            )

            try:

                ejecutar_pip(
                    [
                        "install",
                        "--upgrade",
                        nombre,
                        "--no-warn-script-location"
                    ]
                )

                updated.append(
                    f"{nombre}: {actual} -> {nueva}"
                )

                print(
                    f"[{hora()}] ✅ {nombre} actualizado correctamente."
                )

            except subprocess.CalledProcessError as error:
                print(f"\n[{hora()}] ❌ Error ejecutando pip (código {error.returncode}).")
                for salida in (error.stderr, error.stdout):
                    if salida and salida.strip():
                        print(salida.strip())

        # ----------------------------------------------------
        # 4. COMPROBAR DEPENDENCIAS
        # ----------------------------------------------------

        print("\n" + "=" * 60)
        print("COMPROBANDO DEPENDENCIAS")
        print("=" * 60)

        comprobacion = ejecutar_pip(
            ["check"],
            capture=True
        )

        if comprobacion.stdout.strip():
            print(comprobacion.stdout)

        print(f"[{hora()}] ✅ Dependencias comprobadas.")

    except subprocess.CalledProcessError as error:

        print(f"\n[{hora()}] ❌ Error ejecutando pip: {error}")

    except Exception as error:

        print(f"\n[{hora()}] ❌ Error inesperado: {error}")

    finally:

        mostrar_resumen()

        print(f"\n[{hora()}] Proceso finalizado.\n")


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":
    actualizar_librerias()