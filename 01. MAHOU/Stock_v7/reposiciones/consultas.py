"""Consultas de solo lectura para el informe nuevo. No inventa campos de XGA."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from datetime import date, datetime, time, timedelta
import pandas as pd
from .simulador import ref

COLUMNAS_FCP = ['FCP Mayor o igual', 'FCP Exactamente igual', 'FCP según % vida útil']
SQL_ALBARANES = '''SELECT DISTINCT RTRIM(ID_Doc) AS ID_Doc, RTRIM(AlbaranDoc) AS [Albarán],
    ID_Extraccion AS Extraccion
FROM vDocumentos
WHERE ID_Cliente = 944 AND ID_Almacen = 221
  AND CodigoDivisionCliente = '1084' AND CodigoTipoEstado IN ('000','010')
  AND CodigoTipoDocumento = 'ALB'
  AND FechaDoc >= :doc_inicio AND FechaDoc < :doc_fin
'''
SQL_CARGAS = '''SELECT RTRIM(AlbaranDoc) AS [Albarán], FechaTeoricaCargaDoc AS [Fecha de Carga]
FROM Documentos
WHERE ID_Cliente = 944 AND ID_Almacen = 221 AND ID_DivisionCliente = '1866'
  AND ID_TipoDocumento IN (1, 3)
  AND FechaTeoricaCargaDoc >= :inicio AND FechaTeoricaCargaDoc < :fin
'''

def cruzar_cabeceras(albaranes, cargas):
    albaranes=albaranes.copy(); cargas=cargas.copy()
    for df in (albaranes,cargas):
        df['Albarán']=df['Albarán'].map(ref)
    albaranes=albaranes[albaranes['Albarán'].ne('')]
    cargas=cargas[cargas['Albarán'].ne('')].copy()
    cargas['Fecha de Carga']=pd.to_datetime(cargas['Fecha de Carga'],errors='coerce')
    cargas=cargas.dropna(subset=['Fecha de Carga']).groupby('Albarán',as_index=False)['Fecha de Carga'].min()
    cab=albaranes.merge(cargas,on='Albarán',how='left',validate='m:1')
    sin_fecha=cab['Fecha de Carga'].isna()
    print(f'ALB 000/010: {len(albaranes)} | Albaranes con carga en intervalo: {len(cargas)} | Coincidencias: {(~sin_fecha).sum()} | Sin coincidencia: {sin_fecha.sum()}')
    return cab.loc[~sin_fecha].copy()

# Mismo criterio de demanda que faltas: cantidad solicitada de ALB activos.
PENDIENTE_SQL = """CASE WHEN CantidadTeorica IS NULL OR CantidadTeorica < 0
    THEN NULL ELSE CAST(CantidadTeorica AS bigint) END"""


def comprobar_campos(conn):
    from sqlalchemy import text
    for vista, requeridos in [
        ('vDocumentoslineasConsulta', {'CantidadTeorica'}),
        ('vUbicacionesProducto', {'CantidadActualPalet','Reservado'}),
    ]:
        columnas=set(pd.read_sql(text(f'SELECT TOP 0 * FROM {vista}'),conn).columns)
        faltan=requeridos-columnas
        if faltan:
            raise ValueError(f'{vista}: faltan campos {", ".join(sorted(faltan))}')


def por_lotes(conn, consulta, ids, params=None):
    from sqlalchemy import text, bindparam
    q=text(consulta).bindparams(bindparam('ids',expanding=True))
    return pd.concat([pd.read_sql(q,conn,params={**(params or {}),'ids':ids[i:i+1000]})
                      for i in range(0,len(ids),1000)],ignore_index=True)

def limites_fechas(inicio, fin):
    inicial = date.fromisoformat(inicio)
    final = date.fromisoformat(fin)
    if final < inicial:
        raise ValueError('La fecha final no puede ser anterior a la inicial.')
    return {'inicio': datetime.combine(inicial, time.min),
            'fin': datetime.combine(final + timedelta(days=1), time.min)}


def cargar(inicio, fin):
    from sqlalchemy import create_engine, text, bindparam, DateTime
    import descarga_edi_steel
    engine=create_engine('mssql+pyodbc://@XGA_PROD')
    sqlite=create_engine('sqlite:///apoyo.db')
    try:
        print('Consultando pedidos del intervalo...')
        with engine.connect() as conn:
            limites=limites_fechas(inicio, fin)
            q1=text(SQL_ALBARANES).bindparams(bindparam('doc_inicio',type_=DateTime()),bindparam('doc_fin',type_=DateTime()))
            q2=text(SQL_CARGAS).bindparams(bindparam('inicio',type_=DateTime()),bindparam('fin',type_=DateTime()))
            albaranes=pd.read_sql(q1,conn,params={'doc_inicio':limites['inicio']-timedelta(days=7),'doc_fin':limites['fin']+timedelta(days=7)})
            cargas=pd.read_sql(q2,conn,params=limites)
            cab=cruzar_cabeceras(albaranes,cargas)
            if cab.empty: return cab,pd.DataFrame(),pd.DataFrame()
            for k in ('ID_Doc','Albarán','Extraccion'): cab[k]=cab[k].map(ref)
            if cab.duplicated('ID_Doc').any() or cab.duplicated('Albarán').any():
                raise ValueError('Hay documentos o albaranes duplicados: revisar la selección de pedidos')
            ext=[x for x in cab['Extraccion'].unique() if x]
            if ext:
                pct=por_lotes(conn,'''SELECT ID_Extraccion, PorcentajeCargaCompleta
                    FROM vExpedienteExtraccionPorcentajePreparacion WHERE ID_Extraccion IN :ids''',ext)
                pct['ID_Extraccion']=pct['ID_Extraccion'].map(ref)
                porcentajes=pd.to_numeric(pct['PorcentajeCargaCompleta'].astype(str).str.replace('%','',regex=False).str.replace(',','.',regex=False),errors='coerce')
                completas=set(pct.loc[porcentajes.eq(100),'ID_Extraccion'])
                antes=len(cab)
                cab=cab[~cab['Extraccion'].isin(completas)].copy()
                print(f'Extracciones al 100 % excluidas: {antes-len(cab)} | ALB restantes: {len(cab)}')
            if not ext: print('No hay identificadores de extracción informados en los ALB seleccionados.')
            if cab.empty: return cab,pd.DataFrame(),pd.DataFrame()
            comprobar_campos(conn)
            pendiente=PENDIENTE_SQL; disponible='CAST(CantidadActualPalet AS bigint)'
            ids=cab['ID_Doc'].tolist()
            neto=por_lotes(conn,f'''SELECT RTRIM(ID_Doc) AS ID_Doc, CodigoProdClte AS Referencia,
                SUM({pendiente}) AS Pendiente, COUNT(*) AS Lineas, COUNT({pendiente}) AS Informadas,
                MIN({pendiente}) AS Minimo
                FROM vDocumentoslineasConsulta WHERE ID_Cliente=944 AND ID_Doc IN :ids
                GROUP BY RTRIM(ID_Doc), CodigoProdClte''',ids)
            if (neto['Lineas']!=neto['Informadas']).any() or (neto['Minimo']<0).any():
                raise ValueError('Cantidad pendiente sin informar o negativa')
            for k in ('ID_Doc','Referencia'): neto[k]=neto[k].map(ref)
            if neto['Referencia'].eq('').any(): raise ValueError('Línea de pedido sin referencia')
            if not set(ids).issubset(set(neto['ID_Doc'])): raise ValueError('Hay pedidos sin líneas de cantidad pendiente confirmada')
            print(f'Cantidad teórica total (unidades de origen): {neto["Pendiente"].sum()}')
            pedidos=cab.merge(neto[['ID_Doc','Referencia','Pendiente']],on='ID_Doc',validate='1:m')
            antes=len(pedidos)
            pedidos=pedidos[pedidos['Pendiente']>0].copy()
            print(f'Líneas sin pendiente: {antes-len(pedidos)} | Líneas pendientes: {len(pedidos)} | ALB pendientes: {pedidos["ID_Doc"].nunique()}')
            if pedidos.empty: return pedidos,pd.DataFrame(),pd.DataFrame()
            print('Consultando stock libre de suelo y silo...')
            # El SSCC es únicamente una clave interna para no sumar picos físicos como palets completos.
            stock=pd.read_sql(text(f'''SELECT CodigoProdClte AS Referencia, MAX(NombreProdClte) AS [Descripción],
                CaducidadPalet AS Caducidad, MAX(DiasFechaProdClte) AS DiasFechaProdClte,
                CodigoEstadoProd AS Estado, CodigoDeposito AS Deposito,
                CASE WHEN CodigoDeposito='001' THEN SSCCPalet ELSE NULL END AS PaletInterno,
                SUM({disponible}) AS Stock, COUNT(*) AS Lineas, COUNT({disponible}) AS Informadas,
                MIN({disponible}) AS Minimo
                FROM vUbicacionesProducto WHERE ID_Cliente=944 AND ID_Almacen=221
                AND CodigoDeposito IN ('000','001') AND ZonaUbicacion NOT IN ('88','IN','PE','99','77')
                AND CodigoEstadoProd IN ('B','F','J') AND Reservado = 0
                GROUP BY CodigoProdClte,CaducidadPalet,CodigoEstadoProd,CodigoDeposito,
                CASE WHEN CodigoDeposito='001' THEN SSCCPalet ELSE NULL END'''),conn)
            if (stock['Lineas']!=stock['Informadas']).any() or (stock['Minimo']<0).any():
                raise ValueError('Stock libre sin informar o negativo')
            silo=stock[(stock['Deposito'].astype(str).str.strip()=='001') & (stock['Stock']>0)]
            if silo['PaletInterno'].isna().any() or silo['PaletInterno'].astype(str).str.strip().eq('').any() or silo['PaletInterno'].duplicated().any():
                raise ValueError('Hay palets del silo sin identificador interno único; no se pueden distinguir los picos físicos')
        with sqlite.connect() as conn:
            maestro=pd.read_sql(text('SELECT ID_ProdClte, CodigoProdClte AS Referencia, CodigoUnidad, ID_ProdClteSustitutivo, CajasPaletProdClte, DiasCaducidadProdClte FROM maestro_msm'),conn)
        print('Consultando FCP de los EDIs...')
        # Se reutiliza el lector EDI, ahora sin escribir un Excel intermedio.
        edi=descarga_edi_steel.descargar_edi(pedidos[['Albarán']].drop_duplicates(),221,en_memoria=True)
        if edi is None or edi.empty: raise ValueError('No se han podido leer los EDIs')
        resultado=unir_fcp(pedidos,edi,maestro)
        return resultado,stock,maestro
    finally:
        engine.dispose(); sqlite.dispose()

def unir_fcp(pedidos,edi,maestro):
    from .simulador import fecha
    edi=edi.rename(columns={'Pedido':'Albarán'}).copy(); pedidos=pedidos.copy()
    for d in (pedidos,edi):
        for k in ('Albarán','Referencia'): d[k]=d[k].map(ref)
    cols=['Albarán','Referencia']+COLUMNAS_FCP
    edi=edi[cols].drop_duplicates()
    # Ignorar discrepancias en EDIs ajenos a la demanda pendiente.
    edi=edi.merge(pedidos[cols[:2]].drop_duplicates(),on=cols[:2],how='inner')
    if edi.duplicated(cols[:2]).any(): raise ValueError('FCP contradictorias para un pedido/referencia')
    pedidos=pedidos.merge(edi,on=cols[:2],how='left',validate='m:1',indicator=True)
    if pedidos['_merge'].ne('both').any(): raise ValueError('Faltan EDIs de algunos pedidos/referencias; no se puede garantizar FCP')
    porcentaje=pedidos[COLUMNAS_FCP[2]].fillna('').astype(str).str.strip().ne('')
    if porcentaje.any():
        vidas = {}
        for r in maestro.to_dict('records'):
            k = ref(r['Referencia'])
            valor = r.get('DiasCaducidadProdClte')
            if k in vidas and str(vidas[k]) != str(valor):
                raise ValueError(f'Vida útil contradictoria en maestro: {k}')
            vidas[k] = valor
        pedidos[COLUMNAS_FCP[0]]=pedidos[COLUMNAS_FCP[0]].astype(object)
        for idx,r in pedidos.loc[porcentaje].iterrows():
            contexto = f"albarán {r['Albarán']}, referencia {r['Referencia']}"
            try:
                pct = Decimal(str(r[COLUMNAS_FCP[2]]).strip().removesuffix('%').strip().replace(',', '.'))
                dias = Decimal(str(vidas.get(r['Referencia'])))
                if not pct.is_finite() or not 0 <= pct <= 100:
                    raise ValueError('porcentaje fuera de 0–100')
                if not dias.is_finite() or dias <= 0 or dias != dias.to_integral_value():
                    raise ValueError('vida útil total no válida')
                carga = fecha(r['Fecha de Carga'])
                if carga is None: raise ValueError('fecha de carga ausente')
                minimo = carga + timedelta(days=int((dias*pct/100).to_integral_value(rounding=ROUND_CEILING)))
            except (InvalidOperation, ValueError, OverflowError) as exc:
                raise ValueError(f'FCP porcentual no calculable ({contexto}): revisar porcentaje y DiasCaducidadProdClte') from exc
            previa=fecha(r[COLUMNAS_FCP[0]])
            pedidos.at[idx,COLUMNAS_FCP[0]]=max(previa,minimo) if previa is not None else minimo
    return pedidos.drop(columns=['_merge'])
