"""Comprueba el cruce CSV/XLSX y las dos hojas sin conexión corporativa."""
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import cruce_pedidos as cruce


class MotorSimulado:
    def connect(self): return self
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def dispose(self): pass


class ExportacionTests(unittest.TestCase):
    def test_cajas_cubiertas_padre_y_observaciones_fcp_propuestas(self):
        maestro = pd.DataFrame([
            (1, 'PADRE', 'PL ', 365, 2, 77),
            (2, 'CAJAS', 'CJ ', 365, None, 77),
        ], columns=['ID_ProdClte', 'Referencia', 'CodigoUnidad',
                    'DiasCaducidadProdClte', 'ID_ProdClteSustitutivo', 'CajasPaletProdClte'])
        produccion = pd.DataFrame([
            ('PADRE', 'Palet', pd.Timestamp('2026-01-01'), 1),
        ], columns=['Referencia', 'NombreProdClte', 'FechaProduccionPalet', 'Stock'])
        def sql(query, *args, **kwargs):
            return maestro.copy() if 'maestro_msm' in str(query) else produccion.copy()
        for propuesta in [False, True]:
            with self.subTest(propuesta=propuesta), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                pd.DataFrame({'Albarán': ['1'], 'Referencia': ['CAJAS'], 'Palets': [57],
                              'Razón Social': ['Cliente'], 'Descripción': ['Cajas']}).to_csv(root/'pedidos.csv', sep=';', index=False)
                pd.DataFrame({'Pedido': ['1'], 'Referencia': ['CAJAS'], 'FCP Mayor o igual': [''],
                              'FCP Exactamente igual': ['01/01/2027'], 'FCP según % vida útil': ['']}).to_excel(root/'fcp.xlsx', sheet_name='Datos', index=False)
                stock = [('CAJAS', 57, pd.Timestamp('2026-12-31')),
                         ('PADRE', 1, pd.Timestamp('2027-01-02' if propuesta else '2027-01-01'))]
                if propuesta:
                    stock.append(('PADRE', 1, pd.Timestamp('2027-01-03')))
                pd.DataFrame(stock, columns=['Referencia', 'Stock', 'Caducidad']).to_excel(root/'stock.xlsx', index=False)
                os_export = types.SimpleNamespace(path=types.SimpleNamespace(join=lambda a,b: str(root/b)))
                with patch.object(cruce, 'create_engine', return_value=MotorSimulado()), \
                     patch.object(cruce.pd, 'read_sql', side_effect=sql), patch.object(cruce, 'os', os_export):
                    resultado = cruce.cruce_archivos(root/'pedidos.csv', root/'fcp.xlsx', root/'stock.xlsx', 221)
                archivo = next(root.glob('cruce_pedidos_*.xlsx'))
                datos = pd.read_excel(archivo, sheet_name='Datos').fillna('')
                supervisores = pd.read_excel(archivo, sheet_name='Faltas').fillna('')
                self.assertEqual(len(supervisores), 1)
                self.assertIn('PADRE', datos.iloc[0].Observaciones)
                if propuesta:
                    self.assertEqual(resultado.iloc[0].Resultado_Final, 'Pendiente aceptación')
                    self.assertIn('02/01/2027', supervisores.iloc[0].OBSERVACIONES)
                    self.assertIn('03/01/2027', supervisores.iloc[0].OBSERVACIONES)
                else:
                    self.assertEqual(resultado.iloc[0].Resultado_Final, 'OK')
                    self.assertEqual(supervisores.iloc[0].TIPO, 'Información de cobertura')
                    self.assertEqual(supervisores.iloc[0].INCIDENCIA, '')
