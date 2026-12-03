# Reposiciones de silo · Steel 221

## Instalación
- Copiar el contenido del ZIP sobre la carpeta actual, conservando `apoyo.db`, los datos históricos y las configuraciones locales.
- Ejecutar `python run_faltas.py` y elegir 9. El 10 es Salir. Opcionalmente, en Windows, abrir `Abrir_faltas.bat` si Python está en el PATH.
- El Excel se guarda en el directorio de trabajo. No se realizan movimientos ni escrituras en XGA.
- Seleccionar fecha inicial y final (inclusive: desde 00:00 inicial inclusive hasta las 00:00 del día posterior al final exclusive). La carga se ordena cronológicamente, con albarán y referencia como desempate.

## Integración XGA — versión piloto
- Demanda por línea: CantidadTeorica, como faltas. No se consulta ni se resta la cantidad servida. Se excluyen extracciones al 100 % y stock reservado. La preparación parcial no se descuenta por línea; el piloto puede sobreestimar necesidades. Validar antes de trasladar.
- Stock libre: CantidadActualPalet exclusivamente con Reservado = 0. Se excluye el palet completo si Reservado = 1, y también si no está informado.
- FCP porcentual: fecha de carga + redondeo al alza de DiasCaducidadProdClte × porcentaje / 100, usando maestro_msm en apoyo.db. Sin FCP informada en un EDI localizado, se aplica BFJ, depósito, KDU y FEFO, excluyendo caducidades anteriores a la carga o al día actual. Se mantiene la comprobación de EDIs ausentes y de porcentajes o vidas útiles inválidos.
- No se realizan escrituras en XGA. No se ha probado la conexión real desde el entorno de desarrollo.

## Reglas
B → F → J, después 000 → 001, preferencia no KDU dentro del mismo estado y depósito, FEFO, y referencia original como desempate en igualdad de caducidad. Exacta implica igualdad; mínima implica fecha igual o posterior. No hay propuestas de FCP relajada en reposiciones. Los sustitutos directos/inversos se convierten a cajas usando el maestro local. Se consume la demanda teórica de los ALB seleccionados y se cubre el máximo; los sobrantes trasladados se incorporan al suelo virtual. El silo conserva el identificador de palet exclusivamente en memoria para distinguir picos físicos; no aparece en los Excel. Se informa el número de palets completos y las cajas pico por separado. Los picos nunca se suman como si fueran un palet físico completo.

## Excel
- Reposiciones: referencia, descripción, FCP real, estado, KDU, cajas, palets completos y cajas pico.
- Roturas suelo: primera línea por referencia con demanda cubierta desde silo o falta residual.
- Detalle pedidos: demanda neta, aportación de cada depósito y falta residual, en cajas.
- Detalle traslados: movimiento propuesto asociado al pedido y fecha de carga.

## Pruebas
`python -m unittest discover -s tests -v`. Las pruebas usan datos ficticios. El motor de faltas original no se refactoriza; únicamente se elimina la selección/ruta activa de Interim. El nuevo motor utiliza stock indexado, factores de conversión cacheados, filtros de carga SQL y datos en memoria; los tiempos reales requieren un benchmark en el almacén.

## Precauciones
El lector EDI original contiene credenciales incrustadas y utiliza una carpeta temporal compartida. Se conserva su comportamiento para mantener compatibilidad; no ejecutar dos procesos de descarga simultáneamente. Conviene externalizar credenciales y aislar directorios en una revisión posterior. El paquete no contiene datos de producción, maestro ni informes históricos.

Selección ALB: estados 000 y 010, cabeceras y cargas consultadas por separado como en faltas. Solo se simulan coincidencias con fecha de carga en el intervalo. Se muestran contadores de selección y exclusiones.
