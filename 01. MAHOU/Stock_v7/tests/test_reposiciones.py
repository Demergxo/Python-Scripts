import unittest
import pandas as pd
from reposiciones.simulador import simular
from reposiciones.exportador import exportar
from tempfile import TemporaryDirectory
from pathlib import Path
import os

class Reposiciones(unittest.TestCase):
    def setUp(self):
        self.maestro=pd.DataFrame([dict(Referencia='A',ID_ProdClte=1,ID_ProdClteSustitutivo=2,CodigoUnidad='CJ',CajasPaletProdClte=80),dict(Referencia='B',ID_ProdClte=2,ID_ProdClteSustitutivo=None,CodigoUnidad='PL',CajasPaletProdClte=80)])
    def lote(self,n,dep='000',estado='B',cad='2027-06-01',ref='A'):
        return {'Referencia':ref,'Stock':n,'Deposito':dep,'Estado':estado,'Caducidad':cad,'DiasFechaProdClte':0,'Descripción':ref}
    def pedido(self,n,id='1',ref='A',minima=None,exacta=None,carga='2026-12-01 08:00'):
        return {'Referencia':ref,'Pendiente':n,'Albarán':id,'Fecha de Carga':carga,'FCP Mayor o igual':minima,'FCP Exactamente igual':exacta}
    def sim(self,p,s): return simular(pd.DataFrame(p),pd.DataFrame(s),self.maestro,hoy='2026-11-30')
    def test_suelo(self):
        m,d=self.sim([self.pedido(50)],[self.lote(80),self.lote(80,'001')]); self.assertEqual(m,[]);self.assertEqual(d[0]['Suelo cajas'],50)
    def test_redondeo_y_sobrante(self):
        m,d=self.sim([self.pedido(100),self.pedido(50,'2',carga='2026-12-01 09:00')],[self.lote(80),self.lote(160,'001')]); self.assertEqual(len(m),1);self.assertEqual(m[0]['Cajas'],80);self.assertEqual(d[1]['Suelo cajas'],50)
    def test_parcial(self):
        m,d=self.sim([self.pedido(200)],[self.lote(30),self.lote(100,'001')]);self.assertEqual(d[0]['Falta cajas'],70);self.assertEqual(m[0]['Palets completos'],1);self.assertEqual(m[0]['Cajas pico'],20)
    def test_bfj(self):
        m,d=self.sim([self.pedido(80)],[self.lote(80,estado='F'),self.lote(80,'001','B')]);self.assertEqual(m[0]['Estado'],'B')
    def test_fcp(self):
        m,d=self.sim([self.pedido(80,minima='2027-05-01')],[self.lote(80,cad='2027-04-01'),self.lote(80,'001',cad='2027-05-15')]);self.assertEqual(m[0]['Cajas'],80)
    def test_exacta_no_relaja(self):
        m,d=self.sim([self.pedido(80,exacta='2027-05-01')],[self.lote(80,'001',cad='2027-05-15')]);self.assertEqual(m,[]);self.assertEqual(d[0]['Falta cajas'],80)
    def test_fefo(self):
        m,d=self.sim([self.pedido(80)],[self.lote(80,'001',cad='2027-07-01'),self.lote(80,'001',cad='2027-05-01')]);self.assertEqual(str(m[0]['FCP'].date()),'2027-05-01')
    def test_sustitutivo(self):
        m,d=self.sim([self.pedido(100)],[self.lote(2,'001',ref='B')]);self.assertEqual(m[0]['Cajas'],160);self.assertEqual(d[0]['Falta cajas'],0)
    def test_inverso(self):
        m,d=self.sim([self.pedido(1,ref='B')],[self.lote(80,'001')]);self.assertEqual(m[0]['Cajas'],80)
    def test_orden_y_rotura(self):
        m,d=self.sim([self.pedido(80,'2',carga='2026-12-01 09:00'),self.pedido(80,'1')],[self.lote(80,'001')]);self.assertEqual(d[0]['Pedido'],'1');self.assertEqual(d[1]['Falta cajas'],80)
    def test_caducado_en_carga(self):
        m,d=self.sim([self.pedido(80,carga='2026-12-03')],[self.lote(80,'001',cad='2026-12-02')]);self.assertEqual(m,[])
    def test_estado_y_deposito(self):
        m,d=self.sim([self.pedido(80)],[self.lote(80,'001','F'),self.lote(80,'000','J')]);self.assertEqual(m[0]['Estado'],'F')
    def test_dos_picos_no_son_un_palet(self):
        m,d=self.sim([self.pedido(80)],[self.lote(40,'001'),self.lote(40,'001')]); self.assertEqual(sum(x['Palets completos'] for x in m),0); self.assertEqual(sum(x['Cajas pico'] for x in m),80)
    def test_cantidad_pendiente(self):
        p=self.pedido(20); p['Palets']=200
        m,d=self.sim([p],[self.lote(80,'001')]); self.assertEqual(d[0]['Demanda cajas'],20); self.assertEqual(m[0]['Cajas'],80)
    def test_prioridad_no_kdu(self):
        antiguo=self.lote(80,'001',cad='2026-12-10'); antiguo['DiasFechaProdClte']=30
        m,d=self.sim([self.pedido(80)],[antiguo,self.lote(80,'001',cad='2027-01-01')]); self.assertFalse(m[0]['KDU'])
    def test_edi_ausente(self):
        from reposiciones.consultas import unir_fcp
        p=pd.DataFrame([{'Albarán':'1','Referencia':'A','ID_Doc':'9'}])
        e=pd.DataFrame([{'Pedido':'2','Referencia':'A','FCP Mayor o igual':None,'FCP Exactamente igual':None,'FCP según % vida útil':None}])
        with self.assertRaisesRegex(ValueError,'Faltan EDIs'): unir_fcp(p,e,self.maestro)
    def fcp_datos(self, porcentaje='75', dias=180, minima=None):
        p=pd.DataFrame([self.pedido(80)]).drop(columns=['FCP Mayor o igual','FCP Exactamente igual'])
        e=pd.DataFrame([{'Pedido':'1','Referencia':'A','FCP Mayor o igual':minima,'FCP Exactamente igual':None,'FCP según % vida útil':porcentaje}])
        maestro=self.maestro.assign(DiasCaducidadProdClte=dias)
        return p,e,maestro
    def test_porcentaje_calculado(self):
        from reposiciones.consultas import unir_fcp
        r=unir_fcp(*self.fcp_datos())
        self.assertEqual(r.iloc[0]['FCP Mayor o igual'],pd.Timestamp('2027-04-15'))
    def test_porcentaje_redondeo(self):
        from reposiciones.consultas import unir_fcp
        r=unir_fcp(*self.fcp_datos('50,5%', 101))
        self.assertEqual(r.iloc[0]['FCP Mayor o igual'],pd.Timestamp('2027-01-22'))
    def test_porcentaje_minima_mas_estricta(self):
        from reposiciones.consultas import unir_fcp
        r=unir_fcp(*self.fcp_datos(minima='2027-05-01'))
        self.assertEqual(r.iloc[0]['FCP Mayor o igual'],pd.Timestamp('2027-05-01'))
    def test_porcentaje_invalido(self):
        from reposiciones.consultas import unir_fcp
        for pct,dias in [('101',180),('75',None),('75',0),('x',180)]:
            with self.assertRaisesRegex(ValueError,'FCP porcentual no calculable'): unir_fcp(*self.fcp_datos(pct,dias))
    def test_sin_fcp_bfj_fefo(self):
        from reposiciones.consultas import unir_fcp
        p,e,m=self.fcp_datos(None,None)
        # La FCP viene únicamente del EDI en el flujo real.
        r=unir_fcp(p,e,m)
        mov,d=self.sim(r.to_dict('records'),[self.lote(80,estado='F'),self.lote(80,'001',cad='2027-07-01'),self.lote(80,'001',cad='2027-05-01')])
        self.assertEqual(mov[0]['FCP'],pd.Timestamp('2027-05-01'))
    def test_sql_demanda_teorica_por_linea(self):
        import sqlite3
        from reposiciones.consultas import PENDIENTE_SQL
        with sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE lineas (CantidadTeorica int)')
            c.executemany('INSERT INTO lineas VALUES (?)', [(100,),(20,),(10,),(50,),(20,),(-1,),(None,)])
            valores=[r[0] for r in c.execute(f'SELECT {PENDIENTE_SQL} FROM lineas')]
        self.assertEqual(valores,[100,20,10,50,20,None,None])

    def test_cruce_cabeceras(self):
        from reposiciones.consultas import cruzar_cabeceras
        a=pd.DataFrame({'Albarán':[' A ','B','C'],'ID_Doc':[1,2,3],'Extraccion':[None,None,None]})
        c=pd.DataFrame({'Albarán':['A','A','B'],'Fecha de Carga':['2026-12-01 08:00','2026-12-01 00:00','2026-12-01 09:00']})
        r=cruzar_cabeceras(a,c)
        self.assertEqual(list(r['ID_Doc']),[1,2])
        self.assertEqual(r.iloc[0]['Fecha de Carga'],pd.Timestamp('2026-12-01'))
    def test_limites_dia_natural(self):
        from reposiciones.consultas import limites_fechas, SQL_ALBARANES, SQL_CARGAS
        r=limites_fechas('2026-11-30','2026-12-01')
        self.assertEqual(r['inicio'],pd.Timestamp('2026-11-30'))
        self.assertEqual(r['fin'],pd.Timestamp('2026-12-02'))
        self.assertIn("IN ('000','010')",SQL_ALBARANES)
        self.assertIn('FechaTeoricaCargaDoc < :fin',SQL_CARGAS)

    def test_exportar(self):
        m,d=self.sim([self.pedido(80)],[self.lote(80,'001')]); antes=Path.cwd()
        with TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp); ruta=exportar(m,d,'2026-12-01','2026-12-01')
                with pd.ExcelFile(ruta) as libro: self.assertEqual(len(libro.sheet_names),4)
                self.assertTrue(exportar([],[],'2026-12-01','2026-12-02').exists())
            finally: os.chdir(antes)

if __name__=='__main__': unittest.main()
