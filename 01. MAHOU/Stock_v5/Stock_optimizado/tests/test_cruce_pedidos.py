import unittest
from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cruce_pedidos import simular_pedidos, preparar_hoja_supervisores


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
            })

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
        self.assertEqual(r.iloc[0].Resultado_Final, 'Pendiente aceptación')
        self.assertEqual(r.iloc[0].CajasDisponibles, 0)

    def test_cajas_padre_cumple_exacta_aunque_cajas_no(self):
        posterior = self.fecha + pd.Timedelta(days=1)
        r = self.simular(self.pedidos([57, 20, 1], ['CAJAS'] * 3, exacta=self.fecha),
                         [('CAJAS', 100, posterior), ('PADRE', 1, self.fecha)])
        self.assertEqual(r.Resultado_Final.tolist(), ['OK', 'OK', 'Pendiente aceptación'])
        self.assertEqual(r.iloc[0].MotivoRotura, '')
        self.assertIn('57 CJ fecha 01/01/2027', r.iloc[0].Observaciones)
        self.assertEqual(r.iloc[0].CajasAportadas_Sustitutiva, 57)
        hoja = preparar_hoja_supervisores(r, 221)
        self.assertEqual(hoja.iloc[0]['TIPO'], 'Información de cobertura')
        self.assertEqual(hoja.iloc[0]['INCIDENCIA'], '')

    def test_cajas_padre_cumple_minima(self):
        r = self.simular(self.pedidos([57], ['CAJAS'], minima=self.fecha),
                         [('CAJAS', 57, self.fecha - pd.Timedelta(days=1)),
                          ('PADRE', 1, self.fecha + pd.Timedelta(days=1))])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertEqual(r.iloc[0].CajasFaltantes, 0)
        self.assertEqual(r.iloc[0].ReferenciaSustitutivaUsada, 'PADRE')

    def test_observaciones_todas_fechas_exactas_y_cobertura(self):
        manana = self.fecha + pd.Timedelta(days=1)
        siguiente = self.fecha + pd.Timedelta(days=2)
        r = self.simular(self.pedidos([77], ['CAJAS'], exacta=self.fecha),
                         [('CAJAS', 57, manana), ('PADRE', 1, siguiente)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Pendiente aceptación')
        self.assertEqual(r.iloc[0].Observaciones, '1 PL fecha 03/01/2027')

    def test_relajar_minima_propuesta_no_reserva(self):
        r = self.simular(self.pedidos([77, 77], ['CAJAS'] * 2, minima=self.fecha),
                         [('CAJAS', 20, self.fecha),
                          ('PADRE', 1, self.fecha - pd.Timedelta(days=1))])
        self.assertEqual(r.Resultado_Final.tolist(), ['Pendiente aceptación'] * 2)
        self.assertIn('31/12/2026', r.iloc[0].Observaciones)
        self.assertEqual(r.iloc[0].CajasDisponibles, 20)

    def test_fechas_parciales_no_se_aceptan_como_exacta(self):
        r = self.simular(self.pedidos([77], ['CAJAS'], exacta=self.fecha),
                         [('CAJAS', 40, self.fecha + pd.Timedelta(days=1)),
                          ('PADRE', 0.5, self.fecha + pd.Timedelta(days=2))])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')
        self.assertEqual(r.iloc[0].Observaciones, 'Sin stock compatible para completar el pedido.')

    def test_exacta_sin_posterior_acumula_anteriores_mas_proximas(self):
        pedidos = self.pedidos([77], ['CAJAS'], exacta=self.fecha)
        r = self.simular(pedidos, [
            ('CAJAS', 40, self.fecha - pd.Timedelta(days=1)),
            ('CAJAS', 37, self.fecha - pd.Timedelta(days=2)),
        ])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Pendiente aceptación')
        self.assertIn('40 CJ fecha 31/12/2026', r.iloc[0].Observaciones)
        self.assertIn('37 CJ fecha 30/12/2026', r.iloc[0].Observaciones)

    def test_estados_j_f_se_muestran_como_kdu(self):
        stock = pd.DataFrame([
            ('CAJAS', 20, self.fecha - pd.Timedelta(days=1), 'J'),
            ('CAJAS', 57, self.fecha - pd.Timedelta(days=2), 'F'),
        ], columns=['Referencia', 'Stock', 'Caducidad', 'Estado'])
        r = simular_pedidos(self.pedidos([77], ['CAJAS'], exacta=self.fecha), stock, self.maestro,
                            fecha_hoy='2026-01-01')
        self.assertEqual(r.iloc[0].Resultado_Final, 'Pendiente aceptación')
        self.assertIn('KDU', r.iloc[0].Observaciones)
        self.assertNotIn(' J ', r.iloc[0].Observaciones)
        self.assertNotIn(' F ', r.iloc[0].Observaciones)

    def test_caducidad_real_vencida_no_se_propone(self):
        stock = pd.DataFrame([
            ('CAJAS', 77, pd.Timestamp('2026-01-31'), 'B', 30),
        ], columns=['Referencia', 'Stock', 'Caducidad', 'Estado', 'DiasFechaProdClte'])
        r = simular_pedidos(self.pedidos([77], ['CAJAS'], exacta=self.fecha), stock, self.maestro,
                            fecha_hoy='2026-02-01')
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')
        self.assertEqual(r.iloc[0].Observaciones, 'Sin stock compatible para completar el pedido.')

    def test_dentro_de_dias_fecha_prod_clte_se_avisa_como_kdu(self):
        stock = pd.DataFrame([
            ('CAJAS', 77, pd.Timestamp('2027-01-01'), 'B', 10),
        ], columns=['Referencia', 'Stock', 'Caducidad', 'Estado', 'DiasFechaProdClte'])
        r = simular_pedidos(self.pedidos([77], ['CAJAS'], exacta=self.fecha), stock, self.maestro,
                            fecha_hoy='2026-12-25')
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertIn('77 CJ KDU fecha 01/01/2027', r.iloc[0].Observaciones)

    def test_fuera_de_dias_fecha_prod_clte_no_se_marca_kdu(self):
        stock = pd.DataFrame([
            ('CAJAS', 77, pd.Timestamp('2027-01-01'), 'B', 5),
        ], columns=['Referencia', 'Stock', 'Caducidad', 'Estado', 'DiasFechaProdClte'])
        r = simular_pedidos(self.pedidos([77], ['CAJAS'], exacta=self.fecha), stock, self.maestro,
                            fecha_hoy='2026-12-25')
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertEqual(r.iloc[0].Observaciones, '')

    def test_fraccion_de_palet_se_muestra_como_cajas(self):
        # 3 CJ de un palet de 77 son 0.038961 PL internamente, pero el mensaje
        # operativo debe mostrar 3 CJ, nunca una fracción de palet.
        r = self.simular(self.pedidos([3], ['CAJAS']), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertIn('3 CJ fecha 01/01/2027', r.iloc[0].Observaciones)
        self.assertNotIn('0.038', r.iloc[0].Observaciones)

    def test_palet_completo_sigue_mostrandose_como_palet(self):
        r = self.simular(self.pedidos([77], ['CAJAS']), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        self.assertIn('1 PL fecha 01/01/2027', r.iloc[0].Observaciones)

    def test_aviso_conversion_indica_direccion(self):
        # PADRE cubierto con CAJAS = Padre -> Hijo
        r = self.simular(self.pedidos([1]), [('CAJAS', 77, self.fecha)])
        self.assertEqual(r.iloc[0].AvisoConversion, 'Padre -> Hijo')
        # CAJAS cubierta con PADRE = Hijo -> Padre
        r = self.simular(self.pedidos([77], ['CAJAS']), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.iloc[0].AvisoConversion, 'Hijo -> Padre')

    def test_kdu_ok_aparece_como_aviso_para_formato_amarillo(self):
        stock = pd.DataFrame([('PADRE', 1, self.fecha, 'J', 0)],
                             columns=['Referencia', 'Stock', 'Caducidad', 'Estado', 'DiasFechaProdClte'])
        r = simular_pedidos(self.pedidos([1]), stock, self.maestro, fecha_hoy='2026-12-01')
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')
        hoja = preparar_hoja_supervisores(r, 221)
        self.assertEqual(hoja.iloc[0]['TIPO'], 'Incidencia / aviso')
        self.assertIn('KDU', hoja.iloc[0]['INCIDENCIA'])

    def test_factor_desconocido_no_inventa_conversion(self):
        self.maestro.loc[0, 'CajasPaletProdClte'] = 0
        r = self.simular(self.pedidos([1]), [('CAJAS', 1000, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'Rotura!')
        self.assertTrue(r.iloc[0].AvisoConversion)

    def test_otros_tipos_permiten_stock_original(self):
        self.maestro.loc[0, 'CodigoUnidad'] = 'BR'
        r = self.simular(self.pedidos([1]), [('PADRE', 1, self.fecha)])
        self.assertEqual(r.iloc[0].Resultado_Final, 'OK')


class SupervisoresTests(unittest.TestCase):
    def test_incluye_anomalias_y_excluye_ok_sin_avisos(self):
        datos = pd.DataFrame({
            'Resultado_Final': ['OK', 'Rotura!', 'Pendiente aceptación', 'Revisar FCP', 'OK', ''],
            'MotivoRotura': ['', 'Stock insuficiente', 'Aceptar fecha', 'Revisar fecha', '', ''],
            'AvisoConversion': ['', '', '', '', 'No se puede convertir: X', ''],
            'Referencia': ['A', 'B', 'C', 'D', 'E', 'F'],
            'CriterioAplicado': ['', '', 'FCP Exactamente igual', '', '', ''],
            'FCP Exactamente igual': ['', '', '01/01/2027', '', '', ''],
            'FechaPropuesta_Final': ['', '', '02/01/2027', '', '', ''],
        })
        hoja = preparar_hoja_supervisores(datos, 221)
        self.assertEqual(hoja.REF.tolist(), ['B', 'C', 'D', 'E'])
        self.assertEqual(hoja.iloc[1]['FCP SOLICITADA'], '01/01/2027')
        self.assertEqual(hoja.iloc[1]['FCP PROPUESTA'], '02/01/2027')
        self.assertIn('No se puede convertir', hoja.iloc[3].INCIDENCIA)
        self.assertEqual(hoja.iloc[3].ESTADO, 'OK')

    def test_hoja_vacia_conserva_cabeceras(self):
        hoja = preparar_hoja_supervisores(pd.DataFrame({'Resultado_Final': ['OK']}), 129)
        self.assertTrue(hoja.empty)
        self.assertIn('INCIDENCIA', hoja.columns)


if __name__ == '__main__':
    unittest.main()
