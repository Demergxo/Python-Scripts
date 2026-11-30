;WITH Parametros AS (
    SELECT
        CAST(%s AS date) AS FechaInicio,
        CAST(%s AS date) AS FechaFin
),

Calendario AS (
    SELECT
        FechaInicio AS Fecha
    FROM Parametros

    UNION ALL

    SELECT
        DATEADD(day, 1, c.Fecha)
    FROM Calendario c
    CROSS JOIN Parametros prm
    WHERE c.Fecha < prm.FechaFin
),

PaletPickingPreparado AS (
    SELECT
        CAST(pp.FechaMvtoPaletPicking AS date) AS Fecha,
        pp.ID_PaletPicking,
        pp.ID_Cliente,
        pp.ID_Doc,
        pp.FechaMvtoPaletPicking
    FROM PaletPicking pp WITH (NOLOCK)
    INNER JOIN Documentos d WITH (NOLOCK)
        ON d.ID_Cliente = pp.ID_Cliente
       AND d.ID_Doc = pp.ID_Doc
    CROSS JOIN Parametros prm
    WHERE pp.ID_Cliente = 944
      AND d.ID_Almacen = 221
      AND pp.FechaMvtoPaletPicking >= prm.FechaInicio
      AND pp.FechaMvtoPaletPicking < DATEADD(day, 1, prm.FechaFin)
),

MovimientosPreparacion AS (
    SELECT
        pp.Fecha,
        pp.ID_PaletPicking,
        mp.ID_TipoPicking,
        mp.CantidadConfirmadaMvtoPalet,
        ld.ID_ProdClte,
        pc.ID_UndAlmacenaje,
        pc.UndEstucheProdClte,
        pc.EstCajaProdClte,
        pc.CajasPaletProdClte,

        CASE
            WHEN mp.ID_TipoPicking < 4 THEN
                1.0 * mp.CantidadConfirmadaMvtoPalet
                /
                NULLIF(
                    CASE
                        WHEN pc.ID_UndAlmacenaje = 1
                            THEN pc.UndEstucheProdClte
                               * pc.EstCajaProdClte
                        WHEN pc.ID_UndAlmacenaje = 2
                            THEN pc.EstCajaProdClte
                        WHEN pc.ID_UndAlmacenaje = 3
                            THEN 1
                        ELSE 1
                    END,
                    0
                )
            ELSE 0
        END AS CajasEquivalentes

    FROM PaletPickingPreparado pp

    INNER JOIN MovimientosPalets mp WITH (NOLOCK)
        ON mp.ID_PaletPicking = pp.ID_PaletPicking
       AND mp.ID_Cliente = pp.ID_Cliente
       AND mp.ID_Doc = pp.ID_Doc

    INNER JOIN LineasDocumentos ld WITH (NOLOCK)
        ON ld.ID_Cliente = mp.ID_Cliente
       AND ld.ID_Doc = mp.ID_Doc
       AND ld.ID_LineaDoc = mp.ID_LineaDoc

    INNER JOIN ProductosClientes pc WITH (NOLOCK)
        ON pc.ID_Cliente = ld.ID_Cliente
       AND pc.ID_ProdClte = ld.ID_ProdClte

    WHERE mp.TipoMvtoPalet = 'S'
      AND mp.confirmadoMvtoPalet = 1
),

PaletsAgregados AS (
    SELECT
        pp.Fecha,
        pp.ID_PaletPicking,

        MAX(
            CASE
                WHEN mp.ID_TipoPicking = 4 THEN 1
                ELSE 0
            END
        ) AS TieneTipo4,

        COUNT(
            DISTINCT CASE
                WHEN mp.ID_TipoPicking < 4
                    THEN mp.ID_ProdClte
            END
        ) AS NumProdCajas,

        SUM(
            CASE
                WHEN mp.ID_TipoPicking < 4
                    THEN ISNULL(mp.CajasEquivalentes, 0)
                ELSE 0
            END
        ) AS CajasPorPalet,

        MAX(
            CASE
                WHEN mp.ID_TipoPicking < 4
                    THEN mp.CajasPaletProdClte
            END
        ) AS CajasPaletProdClte

    FROM PaletPickingPreparado pp

    LEFT JOIN MovimientosPreparacion mp
        ON mp.Fecha = pp.Fecha
       AND mp.ID_PaletPicking = pp.ID_PaletPicking

    GROUP BY
        pp.Fecha,
        pp.ID_PaletPicking
),

PaletsCompletoConOrigenBase AS (
    SELECT
        pp.Fecha,
        pp.ID_PaletPicking,
        mp.ID_MvtoPalet,

        COALESCE(
            prev_mr.ID_TipoUbicacion,
            prev_any.ID_TipoUbicacion
        ) AS TipoUbicOrigen

    FROM PaletPickingPreparado pp

    INNER JOIN MovimientosPalets mp WITH (NOLOCK)
        ON mp.ID_PaletPicking = pp.ID_PaletPicking
       AND mp.ID_Cliente = pp.ID_Cliente
       AND mp.ID_Doc = pp.ID_Doc

    OUTER APPLY (
        SELECT TOP 1
            u.ID_TipoUbicacion
        FROM MovimientosPalets mp_prev WITH (NOLOCK)
        INNER JOIN Ubicaciones u WITH (NOLOCK)
            ON u.ID_Ubicacion = mp_prev.ID_Ubicacion
        WHERE mp_prev.ID_Palet = mp.ID_Palet
          AND mp_prev.ID_MvtoPalet < mp.ID_MvtoPalet
          AND u.ID_TipoUbicacion IN (1, 2)
        ORDER BY
            mp_prev.ID_MvtoPalet DESC
    ) prev_mr

    OUTER APPLY (
        SELECT TOP 1
            u.ID_TipoUbicacion
        FROM MovimientosPalets mp_prev WITH (NOLOCK)
        INNER JOIN Ubicaciones u WITH (NOLOCK)
            ON u.ID_Ubicacion = mp_prev.ID_Ubicacion
        WHERE mp_prev.ID_Palet = mp.ID_Palet
          AND mp_prev.ID_MvtoPalet < mp.ID_MvtoPalet
          AND u.ID_TipoUbicacion NOT IN (7, 8)
        ORDER BY
            mp_prev.ID_MvtoPalet DESC
    ) prev_any

    WHERE mp.TipoMvtoPalet = 'S'
      AND mp.confirmadoMvtoPalet = 1
      AND mp.ID_TipoPicking = 4
),

PaletsCompletoConOrigenNumerado AS (
    SELECT
        Fecha,
        ID_PaletPicking,
        TipoUbicOrigen,

        ROW_NUMBER() OVER (
            PARTITION BY
                Fecha,
                ID_PaletPicking
            ORDER BY
                ID_MvtoPalet DESC
        ) AS NumeroFila

    FROM PaletsCompletoConOrigenBase
),

PaletsCompletoConOrigen AS (
    SELECT
        Fecha,
        ID_PaletPicking,
        TipoUbicOrigen
    FROM PaletsCompletoConOrigenNumerado
    WHERE NumeroFila = 1
),

ClasificacionPalets AS (
    SELECT
        pa.Fecha,
        pa.ID_PaletPicking,

        CASE
            WHEN pa.TieneTipo4 = 1 THEN
                CASE
                    WHEN pco.TipoUbicOrigen = 2
                        THEN 'Palets Completo Masa'
                    ELSE 'Palets Completo Rack'
                END

            WHEN pa.NumProdCajas > 1
                THEN 'Palets Cajas Multi'

            WHEN pa.NumProdCajas = 1
             AND ISNULL(pa.CajasPaletProdClte, 0) > 0
             AND pa.CajasPorPalet >= pa.CajasPaletProdClte
                THEN 'Palets Cajas Completo'

            ELSE 'Palets Cajas Mono'
        END AS Categoria

    FROM PaletsAgregados pa

    LEFT JOIN PaletsCompletoConOrigen pco
        ON pco.Fecha = pa.Fecha
       AND pco.ID_PaletPicking = pa.ID_PaletPicking
),

PreparadosKPIs AS (
    SELECT
        c.Fecha,

        SUM(
            CASE
                WHEN c.Categoria = 'Palets Cajas Multi'
                    THEN 1
                ELSE 0
            END
        ) AS PaletsCajasMulti,

        SUM(
            CASE
                WHEN c.Categoria = 'Palets Cajas Mono'
                    THEN 1
                ELSE 0
            END
        ) AS PaletsCajasMono,

        SUM(
            CASE
                WHEN c.Categoria = 'Palets Cajas Completo'
                    THEN 1
                ELSE 0
            END
        ) AS PaletsCajasCompleto,

        SUM(
            CASE
                WHEN c.Categoria = 'Palets Completo Masa'
                    THEN 1
                ELSE 0
            END
        ) AS PaletsCompletoMasa,

        SUM(
            CASE
                WHEN c.Categoria = 'Palets Completo Rack'
                    THEN 1
                ELSE 0
            END
        ) AS PaletsCompletoRack,

        COUNT(*) AS PaletsPreparados

    FROM ClasificacionPalets c

    GROUP BY
        c.Fecha
),

CajasTotales AS (
    SELECT
        mp.Fecha,
        SUM(
            ISNULL(mp.CajasEquivalentes, 0)
        ) AS Cajas

    FROM MovimientosPreparacion mp

    WHERE mp.ID_TipoPicking < 4

    GROUP BY
        mp.Fecha
),

PaletPickingBaseCarga AS (
    SELECT DISTINCT
        pp.ID_PaletPicking
    FROM PaletPicking pp WITH (NOLOCK)

    INNER JOIN Documentos d WITH (NOLOCK)
        ON d.ID_Cliente = pp.ID_Cliente
       AND d.ID_Doc = pp.ID_Doc

    WHERE pp.ID_Cliente = 944
      AND d.ID_Almacen = 221
),

Cargados AS (
    SELECT
        CAST(ppe.FechaProceso AS date) AS Fecha,

        COUNT(
            DISTINCT ppe.ID_PaletPicking
        ) AS PaletsCargados,

        COUNT(
            DISTINCT ppe.ID_Expediente
        ) AS Camiones

    FROM PaletPickingExpediente ppe WITH (NOLOCK)

    INNER JOIN PaletPickingBaseCarga pp
        ON pp.ID_PaletPicking = ppe.ID_PaletPicking

    CROSS JOIN Parametros prm

    WHERE ppe.FechaProceso >= prm.FechaInicio
      AND ppe.FechaProceso < DATEADD(day, 1, prm.FechaFin)

    GROUP BY
        CAST(ppe.FechaProceso AS date)
)

SELECT
    cal.Fecha,

    ISNULL(ct.Cajas, 0) AS Cajas,

    ISNULL(
        p.PaletsCajasMulti,
        0
    ) AS PaletsCajasMulti,

    ISNULL(
        p.PaletsCajasMono,
        0
    ) AS PaletsCajasMono,

    ISNULL(
        p.PaletsCajasCompleto,
        0
    ) AS PaletsCajasCompleto,

    ISNULL(
        p.PaletsCompletoMasa,
        0
    ) AS PaletsCompletoMasa,

    ISNULL(
        p.PaletsCompletoRack,
        0
    ) AS PaletsCompletoRack,

    ISNULL(
        p.PaletsPreparados,
        0
    ) AS PaletsPreparados,

    ISNULL(
        car.PaletsCargados,
        0
    ) AS PaletsCargados,

    ISNULL(
        car.Camiones,
        0
    ) AS Camiones

FROM Calendario cal

LEFT JOIN PreparadosKPIs p
    ON p.Fecha = cal.Fecha

LEFT JOIN CajasTotales ct
    ON ct.Fecha = cal.Fecha

LEFT JOIN Cargados car
    ON car.Fecha = cal.Fecha

ORDER BY
    cal.Fecha

OPTION (MAXRECURSION 0, RECOMPILE)