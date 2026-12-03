from pathlib import Path
from datetime import datetime
import pandas as pd

MOV=['Referencia','Descripción','FCP','Estado','KDU','Cajas','Palets completos','Cajas pico','Pedido','Fecha de carga']
DET=['Pedido','Referencia','Fecha de carga','FCP exacta','FCP mínima','Demanda cajas','Suelo cajas','Silo cajas','Falta cajas']
def exportar(movimientos, detalle, inicio, fin):
    m=pd.DataFrame(movimientos,columns=MOV); d=pd.DataFrame(detalle,columns=DET)
    claves=MOV[:5]; cantidades=MOV[5:8]
    resumen=m.groupby(claves,dropna=False,as_index=False)[cantidades].sum() if len(m) else pd.DataFrame(columns=claves+cantidades)
    roturas=d[(d['Silo cajas']>0)|(d['Falta cajas']>0)].sort_values('Fecha de carga').drop_duplicates('Referencia') if len(d) else d.copy()
    ruta=Path.cwd()/f'Reposiciones_{inicio}_{fin}_{datetime.now():%Y%m%d_%H%M%S}.xlsx'
    with pd.ExcelWriter(ruta,engine='xlsxwriter',datetime_format='dd/mm/yyyy hh:mm',engine_kwargs={'options':{'strings_to_formulas':False,'strings_to_urls':False}}) as w:
        for nombre,df in [('Reposiciones',resumen),('Roturas suelo',roturas),('Detalle pedidos',d),('Detalle traslados',m)]:
            df.to_excel(w,sheet_name=nombre,index=False)
            ws=w.sheets[nombre]; ws.freeze_panes(1,0); ws.autofilter(0,0,len(df),len(df.columns)-1)
            for i,c in enumerate(df.columns): ws.set_column(i,i,min(60,max(16,len(c)+2,df[c].astype(str).str.len().max()+2 if len(df) else 0)))
    return ruta
