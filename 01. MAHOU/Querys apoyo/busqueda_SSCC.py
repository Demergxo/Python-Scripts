from sqlalchemy import create_engine, text, bindparam
import pandas as pd
import time
import os


# ============================================================
# CONFIGURACIÓN
# ============================================================

USER = os.getenv("USERNAME")

EXCEL_SSCC = (
    f"C:\\Users\\{USER}\\OneDrive - GXO\\Escritorio\\Archivo_muestra.xlsx"
)

ID_CLIENTE = 944
ID_ALMACENES = (129, 221)

TAMANO_LOTE = 1000


# ============================================================
# LEER SSCC DESDE EXCEL
# ============================================================

def cargar_sscc_excel(ruta_excel):

    df = pd.read_excel(
        ruta_excel,
        dtype=str,
        engine="openpyxl"
    )

    df.columns = df.columns.astype(str).str.strip()

    if "SSCCPalet" not in df.columns:
        raise ValueError(
            "No se encontró la columna 'SSCCPalet'. "
            f"Columnas disponibles: {df.columns.tolist()}"
        )

    sscc = (
        df["SSCCPalet"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    sscc = (
        sscc[sscc.ne("")]
        .drop_duplicates()
        .tolist()
    )

    if not sscc:
        raise ValueError("El Excel no contiene SSCC válidos.")

    return sscc


# ============================================================
# EJECUTAR CONSULTA POR LOTES
# ============================================================

def ejecutar_query_por_lotes(
    conn,
    query,
    valores,
    nombre_parametro,
    tamano_lote=1000
):

    if not valores:
        return pd.DataFrame()

    resultados = []

    total = len(valores)
    total_lotes = (total + tamano_lote - 1) // tamano_lote

    print(
        f"Procesando {total} SSCC "
        f"en {total_lotes} lotes..."
    )

    for numero_lote, inicio in enumerate(
        range(0, total, tamano_lote),
        start=1
    ):

        lote = valores[inicio:inicio + tamano_lote]

        print(
            f"Lote {numero_lote}/{total_lotes} "
            f"({len(lote)} SSCC)"
        )

        df_lote = pd.read_sql(
            query,
            conn,
            params={nombre_parametro: lote}
        )

        if not df_lote.empty:
            resultados.append(df_lote)

    if not resultados:
        return pd.DataFrame()

    return pd.concat(
        resultados,
        ignore_index=True
    )


# ============================================================
# CONSULTA PRINCIPAL
# ============================================================

def consulta_sscc(ruta_excel):

    inicio = time.time()

    fecha_archivo = time.strftime("%Y%m%d%H%M%S")

    # --------------------------------------------------------
    # 1. LEER EXCEL
    # --------------------------------------------------------

    sscc_excel = cargar_sscc_excel(ruta_excel)

    print(f"\nSSCC leídos del Excel: {len(sscc_excel)}")

    # --------------------------------------------------------
    # 2. CONEXIÓN SQL SERVER
    # --------------------------------------------------------

    engine = create_engine("mssql+pyodbc://@XGA_PROD")

    # --------------------------------------------------------
    # 3. CONSULTAR vLineasDocAlm + Documentos
    # --------------------------------------------------------

    query = (
        text("""
            SELECT
                RTRIM(L.SSCCPalet) AS SSCCPalet,
                L.EntradaPalet,
                RTRIM(D.AlbaranDoc) AS Albaran,
                RTRIM(D.CodigoTipoDocumento) AS CodigoTipoDocumento,
                D.FechaProcesoDoc AS [Fecha Proceso]
            FROM vLineasDocAlm AS L
            LEFT JOIN vDocumentos AS D
                ON L.ID_Doc = D.ID_Doc
                AND D.ID_Cliente = :cliente
                AND D.ID_Almacen IN (129, 221)
            WHERE
                L.ID_Cliente = :cliente
                AND L.ID_Almacen IN (129, 221)
                AND RTRIM(L.SSCCPalet) IN :sscc
        """)
        .bindparams(bindparam("sscc", expanding=True))
    )

    resultados = []

    total = len(sscc_excel)
    total_lotes = (total + TAMANO_LOTE - 1) // TAMANO_LOTE

    try:

        with engine.connect() as conn:

            print("\nConsultando SQL Server...\n")

            for numero_lote, inicio_lote in enumerate(
                range(0, total, TAMANO_LOTE),
                start=1
            ):

                lote = sscc_excel[
                    inicio_lote:inicio_lote + TAMANO_LOTE
                ]

                print(
                    f"Lote {numero_lote}/{total_lotes} "
                    f"({len(lote)} SSCC)"
                )

                df_lote = pd.read_sql(
                    query,
                    conn,
                    params={
                        "sscc": lote,
                        "cliente": ID_CLIENTE
                    }
                )

                if not df_lote.empty:
                    resultados.append(df_lote)

    finally:
        engine.dispose()

    # --------------------------------------------------------
    # 4. UNIFICAR RESULTADOS
    # --------------------------------------------------------

    columnas = [
        "SSCCPalet",
        "EntradaPalet",
        "Albaran",
        "CodigoTipoDocumento",
        "Fecha Proceso"
    ]

    if resultados:

        df_sql = pd.concat(
            resultados,
            ignore_index=True
        )

    else:

        df_sql = pd.DataFrame(columns=columnas)

    # --------------------------------------------------------
    # 5. NORMALIZAR SSCC
    # --------------------------------------------------------

    df_sql["SSCCPalet"] = (
        df_sql["SSCCPalet"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    # --------------------------------------------------------
    # 6. CONSERVAR TODOS LOS SSCC DEL EXCEL
    # --------------------------------------------------------

    df_excel = pd.DataFrame({
        "SSCCPalet": sscc_excel
    })

    df_final = df_excel.merge(
        df_sql,
        on="SSCCPalet",
        how="left",
        sort=False
    )

    # IMPORTANTE:
    # No eliminamos duplicados del resultado SQL.
    # Si un SSCC tiene varios documentos,
    # aparecerá una fila por cada registro encontrado.

    # --------------------------------------------------------
    # 7. IDENTIFICAR SSCC NO ENCONTRADOS
    # --------------------------------------------------------

    no_encontrados = ~df_final["SSCCPalet"].isin(
        df_sql["SSCCPalet"]
    )

    df_final.loc[
        no_encontrados,
        "Albaran"
    ] = "Nunca en almacén"

    # --------------------------------------------------------
    # 8. FORMATEAR FECHAS
    # --------------------------------------------------------

    for columna in ["EntradaPalet", "Fecha Proceso"]:

        df_final[columna] = pd.to_datetime(
            df_final[columna],
            errors="coerce"
        )

        df_final[columna] = (
            df_final[columna]
            .dt.strftime("%d/%m/%Y %H:%M:%S")
            .fillna("-")
        )

    # --------------------------------------------------------
    # 9. LIMPIAR ALBARANES
    # --------------------------------------------------------

    df_final["Albaran"] = (
        df_final["Albaran"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    df_final.loc[
        df_final["Albaran"].eq(""),
        "Albaran"
    ] = "-"

    # --------------------------------------------------------
    # 10. ORDENAR COLUMNAS
    # --------------------------------------------------------

    df_final["CodigoTipoDocumento"] = (
        df_final["CodigoTipoDocumento"]
        .astype("string")
        .fillna("")
        .str.strip()
        .replace("", "-")
    )

    df_final = df_final[columnas]

    # --------------------------------------------------------
    # 11. EXPORTAR A EXCEL CON SSCC COMO TEXTO
    # --------------------------------------------------------

    nombre_archivo = f"consulta_sscc_{fecha_archivo}.xlsx"
    nombre_hoja = "Consulta SSCC"

    df_final["SSCCPalet"] = df_final["SSCCPalet"].astype(str)

    with pd.ExcelWriter(nombre_archivo, engine="openpyxl") as writer:
        df_final.to_excel(writer, sheet_name=nombre_hoja, index=False)

        hoja = writer.sheets[nombre_hoja]
        columna_sscc = df_final.columns.get_loc("SSCCPalet") + 1 #type:ignore

        for fila in range(2, hoja.max_row + 1):
            hoja.cell(row=fila, column=columna_sscc).number_format = "@"

        hoja.column_dimensions[
            hoja.cell(row=1, column=columna_sscc).column_letter
        ].width = 24

    # --------------------------------------------------------
    # 12. RESUMEN
    # --------------------------------------------------------

    encontrados = len(
        set(sscc_excel) & set(df_sql["SSCCPalet"])
    )

    print("\n====================================")
    print("CONSULTA FINALIZADA")
    print("====================================")

    print(f"SSCC consultados: {len(sscc_excel)}")
    print(f"SSCC encontrados: {encontrados}")
    print(f"SSCC no encontrados: {len(sscc_excel) - encontrados}")
    print(f"Filas generadas: {len(df_final)}")

    print(f"\nArchivo generado: {nombre_archivo}")

    tiempo_total = time.time() - inicio

    print(f"Tiempo de ejecución: {tiempo_total:.2f} segundos")


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":

    consulta_sscc(EXCEL_SSCC)