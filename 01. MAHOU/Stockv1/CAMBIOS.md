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
13 pruebas del cálculo y comprobación del cruce completo con entradas CSV/XLSX y consultas simuladas, incluidas las hojas Datos/Faltas. Sintaxis de todos los scripts revisada.
No se ha ejecutado contra el SQL Server corporativo ni se ha validado la interfaz gráfica en Windows.
Para ejecutar las pruebas en tu entorno con las dependencias del proyecto:
python -m unittest discover -s tests -v
