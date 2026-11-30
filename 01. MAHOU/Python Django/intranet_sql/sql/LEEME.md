# OUT01: candidata de optimización, no aplicada

La consulta activa en db.sqlite3 se conserva sin cambios. Esta alternativa mueve ROW_NUMBER antes de los dos OUTER APPLY de historial: intenta resolver el origen solo del movimiento final que se conserva por fecha/palet picking. Mantiene las otras ramas y los límites inclusivos de fecha de OUT01. No necesita CREATE, EXEC ni modificar índices.

No se ha ejecutado contra XGA. El optimizador puede reorganizar el trabajo; no se garantiza una mejora por esta reescritura. Validar con plan real y lecturas lógicas, no solo tiempo. Mantiene NOLOCK para no introducir otra diferencia a la vez; datos en movimiento pueden producir diferencias entre dos pruebas incluso con el mismo SQL.

Procedimiento:
1. Crear una consulta de prueba OUT01_TEST en el administrador, con la misma categoría restringida y parámetros Fecha_Inicio/Fecha_Fin (DATE; sumar día = desactivado).
2. Copiar el SQL candidato y comparar ambos resultados con periodos pequeños, incluyendo palets de múltiples movimientos y origen desconocido. Ampliar a un mes solo después.
3. En SSMS sustituir manualmente los dos %s por las mismas fechas ISO tipadas, activar plan de ejecución real y STATISTICS IO/TIME si se dispone de permisos. No pegar esos comandos SET en la aplicación.
4. Verificar todas las columnas, días vacíos, agregados y claves. Si hay empates de ID_MvtoPalet con orígenes diferentes, revisar la clave y definir desempate estable antes de usarla.
5. Solo sustituir OUT01 después de validar equivalencia y rendimiento en el servidor. Mantener copia de SQL anterior.

Otros candidatos para revisar con DBA: índice de MovimientosPalets para ID_Palet / ID_MvtoPalet e ID_Ubicacion; rama PaletPickingBaseCarga sin filtro temporal; trabajo repetido en ramas CTE. No se han creado índices ni cambiado la base externa.
