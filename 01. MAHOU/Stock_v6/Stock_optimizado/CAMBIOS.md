# Revisión del cruce de pedidos — 08/10/2026

## Cálculo
- Las cantidades del pedido y stock representan la unidad propia de cada referencia.
- PL: cantidad × CajasPaletProdClte. CJ: cantidad de cajas, sin multiplicarla otra vez.
- Se puede combinar la referencia original y todas sus sustitutivas directas/inversas.
- Se reserva stock solo si se cubre el 100% de la línea. Una rotura no consume stock parcial.
- Se procesa cada línea completa en el orden del archivo de pedidos, preferencia por referencia original y caducidad más antigua dentro de cada referencia. Todas las líneas comparten stock virtual.
- La relación sustitutiva y unidad vienen del maestro, incluso si no hay stock del código original.
- Ejemplo 1092 (PL) → 1058 (CJ), 77 cajas/palet: 1 palet con 57 cajas da Rotura!, faltan 20; con 77 da OK.
- Si se pide una fecha exacta, solo se valida stock de esa fecha. Si no cubre, se busca la siguiente fecha posterior que cubra la línea completa, combinando referencias de esa misma fecha.
- La propuesta posterior se marca Pendiente aceptación, aparece en Faltas y NO reserva stock. Varias propuestas pueden por tanto ofrecer las mismas existencias: deben recalcularse al aceptar la fecha; no son reservas.
- Si falta un factor o la unidad no es PL/CJ, no se inventa una conversión. El stock original se comprueba en sus unidades, pero la sustitución requiere revisión.
- Una FCP por porcentaje que no pueda calcularse se marca Revisar FCP, sin validar ni reservar.

## Excel
- Resultado_Final: OK, Rotura!, Pendiente aceptación o Revisar FCP.
- StockDisponible_Final se expresa en la unidad de la referencia pedida; puede ser fraccionario.
- CajasNecesarias, CajasDisponibles y CajasFaltantes muestran la cobertura conforme a la FCP solicitada. Una propuesta posterior puede mantener cajas faltantes para la fecha exacta original.
- DetalleCobertura muestra referencias, cantidades, unidades y fechas, con prefijo Reservado, Propuesta o Disponible.
- AvisoConversion identifica referencias que requieren revisar unidad/factor.
- Se sustituyen los nombres ambiguos StockPalets_SustitutivaDisponible y CajasPalet_Sustitutiva por StockUnidades_Sustitutiva y CajasPorUnidad_Sustitutiva. Para múltiples alternativas, consultar DetalleCobertura; no se suman unidades incompatibles.
- CajasAportadas_Sustitutiva indica las cajas aportadas por alternativas al plan mostrado, sin implicar reserva en roturas/propuestas.

## Limpieza
Eliminados: __pycache__ y sus .pyc, work2.py (solo imprimía rutas/usuario), vDocumentos_20260910145922.xlsx, KPIS_inb_out_steel_20260910144010.xlsx y pedidos_20260907160034.csv (resultados históricos).
Se conservan scripts funcionales, bases de datos, clave e icono. No se cambian conexiones ni ubicaciones de salida.

## Validación
15 pruebas del cálculo y comprobación del cruce completo con entradas CSV/XLSX y consultas simuladas, incluidas las hojas Datos/Faltas. Sintaxis de todos los scripts revisada.
No se ha ejecutado contra el SQL Server corporativo ni se ha validado la interfaz gráfica en Windows.
Para ejecutar las pruebas en tu entorno con las dependencias del proyecto:
python -m unittest discover -s tests -v

## Hoja de supervisores ampliada
Se conserva el nombre Faltas y se incluyen todas las líneas con estado de incidencia o avisos de conversión, incluso si Resultado_Final es OK. Los pedidos OK sin avisos se excluyen. Incluye estado, incidencia, condición FCP, fecha solicitada/propuesta, porcentaje solicitado, cajas necesarias/disponibles/faltantes para la condición original y detalle de referencias y cantidades. Las roturas se muestran en rojo; las demás incidencias/avisos en amarillo. Cabecera fija y filtros. Una sustitución correctamente cubierta y sin avisos se considera válida y no aparece como anomalía.

## Revisión inversa y observaciones — 09/10/2026
- Se comprueba explícitamente el caso pedido CJ con stock propio que no cumple FCP y stock PL padre que sí la cumple: se cubre por conversión, queda OK, sin motivo de falta y con Observaciones indicando referencia, cantidad y fecha.
- La hoja de supervisores (nombre Faltas conservado) ahora también informa de las coberturas con alternativas que sí cumplen: TIPO = Información de cobertura, ESTADO = OK, INCIDENCIA vacía y fondo azul. Esto sustituye la regla anterior que excluía coberturas con alternativas válidas. Las incidencias siguen en rojo/amarillo.
- Observaciones figura tanto en Datos como en la hoja de supervisores. Si no se cumple FCP, enumera las fechas alternativas, disponibilidad, si cubren el 100%, referencias, cantidades y fechas del reparto propuesto. Las propuestas no reservan existencias.
- FCP exacta: se informa de las fechas posteriores; cada propuesta mantiene una única fecha exacta. Se selecciona como principal la primera que cubra el 100%. Las alternativas parciales se identifican con su déficit; no se validan mezclando fechas distintas.
- FCP mínima/porcentaje: si no hay cobertura válida, se informa de límites de FCP inferiores que permitirían cubrir el pedido (incluyendo combinaciones de fechas desde ese límite). Requieren aceptación expresa de la relajación; nunca se marcan OK. Se elige el límite inferior más cercano que cubra el 100%.
- Las cantidades informadas corresponden al stock virtual disponible al procesar la línea. Las propuestas de varias líneas pueden compartir stock porque no son reservas.
- Validación actual: 22 pruebas, incluidas generación real de CSV/XLSX con consultas simuladas y lectura de ambas hojas del Excel. No se ha probado la conexión corporativa ni la interfaz Windows.

## Revisión KDU, fechas alternativas y fecha corta — 28/10/2026
- Estados de stock configurables: `ESTADOS_STOCK_NORMAL = ("B",)` y `ESTADOS_KDU = ("J", "F")`. Si J desaparece, se elimina de la variable sin tocar la lógica.
- La consulta de `vUbicacionesProducto` incluye B/J/F, `Estado`, `CaducidadPalet` y `DiasFechaProdClte`. J/F se presentan al usuario exclusivamente como `KDU`.
- La simulación sigue priorizando la FCP solicitada. Para FCP exacta, busca primero la primera fecha posterior que cubra el 100 %. Si ninguna fecha posterior cubre, retrocede desde la fecha solicitada y acumula las fechas anteriores más próximas hasta completar el pedido.
- Para FCP mínima y porcentaje, si no cubre el límite solicitado, se relaja hacia atrás desde la fecha inmediatamente anterior hasta encontrar cobertura completa.
- Las propuestas alternativas continúan sin reservar stock hasta ser aceptadas.
- La validez del stock se determina directamente con `CaducidadPalet` y `DiasFechaProdClte` de `vUbicacionesProducto`: caducado se ignora; dentro del corto se marca KDU. No se deriva ninguna fecha desde producción ni se cruza con el maestro para esta decisión.
- Mensajes operativos simplificados: `3 PL fecha 23/02/2028` o `23 CJ KDU fecha 19/11/2026`. Se elimina del mensaje operativo el detalle redundante de referencias, porcentajes y textos largos; el detalle técnico sigue disponible en las columnas auxiliares.
- Se fuerza `Stock` a `float` en el stock virtual para evitar conversiones implícitas y avisos de pandas al consumir fracciones equivalentes entre PL/CJ.
- Validación: 25 pruebas automáticas superadas, incluyendo J/F -> KDU, acumulación de fechas anteriores y exclusión por fecha corta. Compilación de todos los scripts correcta.


## Corrección de corto desde vUbicacionesProducto — 28/10/2026
- `CaducidadPalet` es la caducidad real. Si es anterior al día de ejecución, la existencia se descarta por completo.
- `DiasFechaProdClte` se obtiene directamente de `vUbicacionesProducto`; ya no se cruza contra `maestro_msm` para decidir el corto.
- Una existencia no caducada cuya `CaducidadPalet` esté a `DiasFechaProdClte` días o menos se puede proponer, pero se etiqueta como `KDU` en el mensaje operativo.
- Los estados configurables J/F siguen etiquetándose como `KDU`, independientemente del corto.


## Corrección v3
- Eliminada por completo la dependencia de la fecha de producción del palet: ese campo no existe en `vUbicacionesProducto`.
- Eliminados los cálculos derivados de producción + días de caducidad y el criterio calculado de porcentaje de vida útil que dependía de esa relación.
- La lógica de caducidad/KDU usa exclusivamente `CaducidadPalet` y `DiasFechaProdClte` del stock.

## v4 - Presentación operativa de conversiones PL/CJ
- Corregida la aparición de fracciones de palet en Observaciones y DetalleCobertura (por ejemplo `0.038961 PL`).
- La conversión interna sigue trabajando en cajas para conservar la precisión y la reserva compartida de stock.
- Cuando solo se utiliza una parte de una referencia expresada en PL, el mensaje muestra las cajas equivalentes: `3 CJ fecha ...`.
- Cuando se utiliza un palet completo, se mantiene la presentación natural: `1 PL fecha ...`.
- Se añadieron pruebas de regresión específicas para ambos casos.

## v5 - Avisos visuales de autorización y dirección de conversión
- En la hoja `Faltas`, cualquier cobertura con `KDU` se clasifica como `Incidencia / aviso` y se pinta en amarillo aunque `Resultado_Final` sea `OK`, porque requiere autorización del cliente.
- Las propuestas con fecha fuera de la condición solicitada continúan como `Pendiente aceptación` y, por tanto, también salen en amarillo.
- `AvisoConversion` indica ahora la dirección de la conversión realmente utilizada: `Padre -> Hijo` o `Hijo -> Padre` (o ambas si intervienen las dos).
- Una conversión válida por sí sola sigue siendo información de cobertura; no se convierte en incidencia amarilla salvo que además exista KDU, fecha pendiente de aceptación u otro error.
- Los errores reales de factor/conversión siguen apareciendo como `No se puede convertir: ...`.

## v6 - Fechas y jerarquía de estados
- Normalización explícita de fechas: los textos `dd/mm/yyyy` se interpretan siempre en formato europeo; los `datetime` de Excel/SQL y los ISO `yyyy-mm-dd` no se reinterpretan.
- Esto evita que una FCP exacta como `01/04/2028` pueda confundirse con `04/01/2028` y generar una propuesta/amarillo incorrectos.
- Jerarquía global de stock configurable: `B -> F -> J`.
- La prioridad de estado se aplica también entre referencia original y padre/hijo: no se usa F/J si existe B compatible suficiente.
- Dentro del mismo estado se prioriza stock que no sea KDU por corto, para reducir autorizaciones innecesarias; después se respeta la lógica de fechas.
- `ESTADOS_KDU` queda ordenado como `(F, J)`; si J desaparece basta con retirarlo de la tupla.
- Añadidas pruebas de fecha europea exacta y prioridad B/F/J. Suite: 32/32 OK.
