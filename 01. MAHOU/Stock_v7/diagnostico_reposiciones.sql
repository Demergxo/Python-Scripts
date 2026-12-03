-- Solo metadatos: no modifica XGA y no devuelve datos de pedidos o palets.
SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME IN ('vDocumentoslineasConsulta','vUbicacionesProducto','vLineasDocumentos')
ORDER BY TABLE_NAME, ORDINAL_POSITION;
