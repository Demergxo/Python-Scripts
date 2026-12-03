"""Simulación independiente; cantidades internas en cajas, sin escritura en XGA."""
from collections import defaultdict
from functools import lru_cache
from decimal import Decimal, ROUND_CEILING
import pandas as pd

D = Decimal

def num(x):
    if pd.isna(x): raise ValueError('Cantidad no informada')
    v = D(str(x))
    if not v.is_finite() or v < 0: raise ValueError(f'Cantidad inválida: {x}')
    return v

def ref(x):
    return str(x).strip().removesuffix('.0') if pd.notna(x) else ''

def fecha(x):
    if pd.isna(x) or not str(x).strip(): return None
    t = pd.to_datetime(x, dayfirst=not str(x)[4:5]=='-', errors='raise')
    return t.normalize()

def simular(pedidos, stock, maestro, hoy=None):
    hoy = fecha(hoy or pd.Timestamp.today())
    productos = {ref(r['Referencia']): r for r in maestro.to_dict('records')}
    ids = {ref(r['ID_ProdClte']): k for k,r in productos.items() if ref(r['ID_ProdClte'])}
    links = defaultdict(set)
    for k,r in productos.items():
        alt = ids.get(ref(r['ID_ProdClteSustitutivo']))
        if alt and alt != k: links[k].add(alt); links[alt].add(k)
    @lru_cache(maxsize=None)
    def factores(k):
        r = productos.get(k)
        if r is None: raise ValueError(f'Referencia sin maestro: {k}')
        p = num(r['CajasPaletProdClte'])
        u = str(r['CodigoUnidad']).strip().upper()
        if u not in ('PL','CJ') or p <= 0: raise ValueError(f'Conversión desconocida: {k}')
        return (p if u=='PL' else D(1)), p
    solicitadas={ref(x) for x in pedidos["Referencia"]}
    relevantes=solicitadas | {a for k in solicitadas for a in links[k]}
    lotes = defaultdict(list)
    for r in stock.to_dict('records'):
        k = ref(r['Referencia'])
        if k not in relevantes: continue
        cad = fecha(r['Caducidad']); estado = str(r['Estado']).strip(); dep = str(r['Deposito']).strip().zfill(3)
        if estado not in ('B','F','J') or dep not in ('000','001') or cad is None or cad < hoy: continue
        cantidad = num(r['Stock'])
        if not cantidad: continue
        f,p = factores(k)
        corto = r.get('DiasFechaProdClte')
        kdu = estado!='B' or (pd.notna(corto) and float(corto)>=0 and (cad-hoy).days<=float(corto))
        lotes[k].append(dict(ref=k,cad=cad,estado=estado,dep=dep,cajas=cantidad*f,p=p,kdu=kdu,desc=r.get('Descripción','')))
    movimientos = []; detalle = []
    pedidos = pedidos.copy(); pedidos['_orden'] = pd.to_datetime(pedidos['Fecha de Carga'],errors='raise')
    if pedidos['_orden'].isna().any(): raise ValueError('Pedidos sin fecha de carga')
    for r in pedidos.sort_values(['_orden','Albarán','Referencia'],kind='stable').to_dict('records'):
        k = ref(r['Referencia']); f,_ = factores(k); necesidad = num(r['Pendiente'])*f
        if not necesidad: continue
        exacta=fecha(r.get('FCP Exactamente igual')); minima=fecha(r.get('FCP Mayor o igual'))
        carga=fecha(r['_orden']); restante=necesidad; suelo=D(0); silo=D(0)
        candidatos = [l for a in [k]+sorted(links[k]) for l in lotes[a] if l['cajas']>0 and l['cad']>=max(hoy,carga) and (exacta is None or l['cad']==exacta) and (minima is None or l['cad']>=minima)]
        # Estado, depósito, corto, FEFO; original desempata a igualdad de fecha.
        candidatos.sort(key=lambda l: ('BFJ'.index(l['estado']),l['dep'],l['kdu'],l['cad'],l['ref']!=k,l['ref'],l['cajas']<l['p']))
        for l in candidatos:
            if restante<=0: break
            tomar=min(restante,l['cajas'])
            if l['dep']=='000':
                l['cajas']-=tomar; suelo+=tomar
            else:
                trasladar=min(l['cajas'],(tomar/l['p']).to_integral_value(rounding=ROUND_CEILING)*l['p'])
                l['cajas']-=trasladar; silo+=tomar
                sobrante=trasladar-tomar
                if sobrante: lotes[l['ref']].append(dict(l,dep='000',cajas=sobrante))
                movimientos.append({'Referencia':l['ref'],'Descripción':l['desc'],'FCP':l['cad'],'Estado':l['estado'],'KDU':l['kdu'],'Cajas':float(trasladar),'Palets completos':int(trasladar//l['p']),'Cajas pico':float(trasladar%l['p']),'Pedido':r['Albarán'],'Fecha de carga':r['_orden']})
            restante-=tomar
        detalle.append({'Pedido':r['Albarán'],'Referencia':k,'Fecha de carga':r['_orden'],'FCP exacta':exacta,'FCP mínima':minima,'Demanda cajas':float(necesidad),'Suelo cajas':float(suelo),'Silo cajas':float(silo),'Falta cajas':float(restante)})
    return movimientos,detalle
