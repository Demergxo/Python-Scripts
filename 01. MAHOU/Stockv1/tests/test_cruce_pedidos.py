import unittest
from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cruce_pedidos import simular_pedidos


class CoberturaTests(unittest.TestCase):
    def setUp(self):
        self.fecha = pd.Timestamp('2027-01-01')
        self.maestro = pd.DataFrame([
            ('1', 'PADRE', 'PL', 77, '2'),
            ('2', 'CAJAS', 'CJ', 77, pd.NA),
            ('3', 'OTRA', 'CJ', 77, '1'),
        ], columns=['ID_ProdClte', 'Referencia', 'CodigoUnidad',
                    'CajasPaletProdClte', 'ID_ProdClteSustitutivo'])

    def pedidos(self, cantidades, refs=None, exacta=pd.NaT, minima=pd.NaT):
        return pd.DataFrame({
            'Referencia': refs or ['PADRE'] * len(cantidades), 'Palets': cantidades,
            'FCP Exactamente igual': exacta, 'FCP Mayor o igual': minima,
            'FechaCaducidadSegunPorcentaje': pd.NaT})

    def stock(self, lineas):
        return pd.DataFrame(lineas, columns=['Referencia', 'Stock', 'Caducidad'])

    def simular(self, pedidos, lineas):
        return simular_pedidos(pedidos, self.stock(lineas), self.maestro)

    def test_57_cajas_no_cubren_palet(self):
        r = self.simular(self.pedidos([1]), [('CAJAS', 57, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')
        self.assertEqual(r.iloc[0].CajasFaltantes, 20)

    def test_77_cajas_cubren_un_palet(self):
        r = self.simular(self.pedidos([1]), [('CAJAS', 77, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertIn('77 CJ', r.iloc[0].DetalleCobertura)

    def test_combinacion_original_directa_inversa(self):
        r = self.simular(self.pedidos([2]), [('PADRE', 1, self.fecha),
                          ('CAJAS', 57, self.fecha), ('OTRA', 20, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertEqual(r.iloc[0].CajasNecesarias, 154)
        self.assertIn('OTRA', r.iloc[0].ReferenciaSustitutivaUsada)

    def test_consumo_compartido_no_duplica_stock(self):
        r = self.simular(self.pedidos([1, 1]), [('CAJAS', 100, self.fecha)])
        self.assertEqual(r.Resultado_Final.tolist(), ['OK', 'Rotura!'])
        self.assertEqual(r.iloc[1].CajasDisponibles, 23)

    def test_rotura_no_reserva_parcial(self):
        r = self.simular(self.pedidos([2, 1]), [('CAJAS', 77, self.fecha)])
        self.assertEqual(r.Resultado_Final.tolist(), ['Rotura!', 'OK'])

    def test_conversion_inversa_y_fraccion(self):
        r = self.simular(self.pedidos([57, 20, 1], ['CAJAS'] * 3), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.Resultado_Final.tolist(), ['OK', 'OK', 'Rotura!'])

    def test_propuesta_exacta_no_valida_ni_reserva(self):
        posterior = self.fecha + pd.Timedelta(days=1)
        r = self.simular(self.pedidos([1, 1], exacta=self.fecha), [('CAJAS', 77, posterior)])
        self.assertEqual(r.Resultado_Final.tolist(), ['Pendiente aceptación'] * 2)
        self.assertEqual(r.iloc[0].FechaPropuesta_Final, posterior)
        self.assertTrue(r.iloc[0].MotivoRotura)

    def test_siguiente_fecha_que_cubra_100(self):
        manana = self.fecha + pd.Timedelta(days=1)
        siguiente = self.fecha + pd.Timedelta(days=2)
        r = self.simular(self.pedidos([1], exacta=self.fecha),
                         [('CAJAS', 57, manana), ('CAJAS', 77, siguiente)])
        self.assertEqual(r.iloc[0].FechaPropuesta_Final, siguiente)
        self.assertEqual(r.iloc[0].Resultado_Final, 'Pendiente aceptación')

    def test_exacta_combina_referencias_misma_fecha(self):
        r = self.simular(self.pedidos([2], exacta=self.fecha),
                         [('PADRE', 1, self.fecha), ('CAJAS', 77, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')

    def test_minima_excluye_stock_anterior(self):
        r = self.simular(self.pedidos([1], minima=self.fecha),
                         [('CAJAS', 77, self.fecha - pd.Timedelta(days=1))])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')

    def test_factor_desconocido_no_inventa_conversion(self):
        self.maestro.loc[0, 'CajasPaletProdClte'] = 0
        r = self.simular(self.pedidos([1]), [('CAJAS', 1000, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')
        self.assertTrue(r.iloc[0].AvisoConversion)

    def test_porcentaje_sin_fecha_no_se_ignora(self):
        pedidos = self.pedidos([1])
        pedidos['FCP según % vida útil'] = '80%'
        r = self.simular(pedidos, [('CAJAS', 77, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Revisar FCP')

    def test_otros_tipos_permiten_stock_original(self):
        self.maestro.loc[0, 'CodigoUnidad'] = 'BR'
        r = self.simular(self.pedidos([1]), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')


if __name__ == '__main__':
    unittest.main()
