# Roadmap — Perú Transparente

> Estado vivo del proyecto. Se prioriza por **valor/esfuerzo** y se mantiene el principio **estático-primero**:
> cada entrega cierra con un release navegable en GitHub Pages y datos trazables a la fuente.
> Última actualización: 28 de diciembre de 2026.

---

## ✅ Logrado (estado actual)

- **590 584 servidores nominales** (PTE, nov-2026) de 786 entidades con datos / 2 308 del catálogo, **con regímenes 276 y 728**
  (nombrados y docentes, 62 % del total) tras corregir el conector (oct-2026) y su tope de 200 páginas (dic-2026),
  que cortaba a MINSA, EsSalud, SUNAT, Ministerio Público y FAP en 6 000 filas por régimen.
- **Índice de 788 494 personas** con trayectoria 2015–2026 + **API histórica en el VPS** (`api.tunky.net/peru`, 2.0 M filas de planilla, 788 k personas).
- **5 637 autoridades** de gob.pe · **AIRHSP/MEF**: 1 334 972 activos del Gobierno Nacional y Regional (dic-2025), pensionistas aparte.
- **Secciones live:** Inicio (contador vivo del costo) · Entidades · Funcionarios (+ jerarquía Sector→Pliego, solo activos) · Personas ·
  Histórico · **Costo** · Contratos (SEACE/OCDS) · Sanciones (RNSSC) · Nuevos funcionarios · Trayectorias · Locadores (**con duración y monto por mes**) ·
  Autoridades · Regiones · **¿Quién publica su planilla?** (cobertura) · FAQ.
- **Tarjeta para compartir** en 15 secciones (OG + stub por ruta).
- **Asistente IA** anclado a los datos del portal vía gateway `ai.tunky.net`.
- **Refresco diario automático** desde la laptop (launchd 22:00): OCDS, contratos, designaciones, duración de órdenes, trayectorias, serie histórica.
- **Re-barrido de planilla reproducible:** `barrido_paralelo.sh` (un trabajador: el PTE se degrada con varios) → `cerrar_barrido.sh`
  (integra sin retroceder, reconstruye, valida, publica y sincroniza el VPS).

---

## Fase A — Consolidar lo que ya existe (corto plazo · semanas)

Pulir y exponer valor que ya está casi listo en los datos.

- [x] **Página de Designaciones/Rotación.** Live en `/nuevos`. El conteo oscilaba (713↔2 872) porque el scraper borraba el CSV y el corte de 10 min lo dejaba a medias; desde dic-2026 acumula y deduplica (historial recuperado de git: 2 976 designaciones).
- [x] **Sección `/costo` "¿Cuánto cuesta el Estado en personal?"** (26-oct-2026, tras revisión adversarial de 25 hallazgos). Pendientes derivados: (a) `build_costo.py` hace red (BCRP/INEI) → correr a mano cada enero + tras nuevo AIRHSP; (b) verificar art. 9.4 Ley 31638 (no leído); (c) universo municipal: AIRHSP no cubre GL (~228k) → buscar fuente; ~~(d) jerarquía con pensionistas ONP~~ hecho con `build_jerarquia.py` (dic-2026); (e) probar visualmente /costo en móvil.
- [x] **Serie histórica diaria + sección "Evolución"** (25-oct-2026): `scripts/snapshot_historico.py`, `data/historico/`, `historico_serie.json`, gráfico en Home. Re-barrido de planilla: nov-2026 (276/728) y dic-2026 (completo, `cerrar_barrido.sh`). Pendiente: programarlo mensual en launchd (no CI: el PTE devuelve 500 al runner).
- [x] ~~**Refresco automático.**~~ Hecho vía laptop (launchd 22:00 + `actualizar.sh`), porque el OECE bloquea las IPs de GitHub Actions (403). Genera OCDS + trayectorias + bot, commitea y despliega solo.
- [ ] **Bot v1.1.** Panel de consumo (`/admin` del gateway), sugerencias contextuales por sección, y memoria de “no sé” honesto. Medir uso real antes de invertir más.
- [x] **Calidad/cobertura como dashboard.** Live en `/cobertura` (dic-2026): entidades sin personal publicado, solo CAS y con 3+ meses de atraso, por tipo y con enlace al PTE. Pendiente: serie mensual de cobertura para ver si mejora.
- [x] **OG/SEO por sección.** 15 tarjetas; corregido `/sueldos`, que redirigía a una ruta inexistente.

## Fase B — Profundidad de datos (mediano plazo)

Cerrar las brechas que convierten el portal en herramienta de **eficiencia del Estado**.

- [ ] **Locadores a escala real.** El OCDS topa en ~página 500 (~10k recientes). Estrategia de barrido por ventanas de fecha / por entidad / enumeración de OCID para cubrir el universo, y **cruce masivo con planilla** (señal de doble percepción — el mayor valor analítico).
- [x] **Locadores: monto mensual vs total.** Hecho (dic-2026): `enriquecer_ordenes_duracion.py` trae `contracts.period` del record OCDS por orden; la tabla muestra meses y monto por mes. Nota original: El feed `/releases` del OCDS **NO trae la duración del contrato** (`award.contractPeriod`=null), así que el monto total confunde (puede ser 6, 10, 12 meses). Pendiente: traer el período desde el endpoint de contrato/record por ocid (o parsear la descripción) → calcular meses + estimado mensual; mientras tanto, etiquetar claramente "monto total · duración no informada".
- [ ] **Presupuesto MEF vinculado por entidad** (PIA/PIM/devengado vía META, no ejecutora). Permite el ratio **gasto vs. personal** = lectura de eficiencia.
- [ ] **Búsqueda full-text real (Supabase).** El esquema y `load_supabase.py` ya existen; cargar los 403k para `buscar_persona()` con fuzzy, en vez de shards por letra.
- [ ] **Declaraciones juradas (Contraloría):** bienes/rentas/intereses + evolución, como hipótesis con confianza (anti-overclaiming).

## Fase C — Plataforma y escala (largo plazo)

- [ ] **Cobertura territorial:** Gobiernos Regionales y Municipalidades (vía ubigeo).
- [ ] **Grafo de poder profundo:** rutas, vecindarios, centralidad; co-ocurrencias persona↔contrato↔entidad.
- [ ] **Alertas/suscripción:** seguir a un funcionario o entidad y recibir cambios (reusar patrón licitaperu/WhatsApp).
- [ ] **Exportación masiva** (CSV/JSON/Parquet) + publicación en datosabiertos.
- [ ] **Validación comunitaria** (correcciones open data con trazabilidad).

---

## Transversal (no negociable)

- **Trazabilidad 100%:** ningún dato sin fuente, URL, fecha y confianza.
- **Anti-overclaiming:** describir y vincular información pública; nunca imputar irregularidades.
- **Estático-primero:** JSON pre-renderizado; backend solo para grafo/búsqueda/exports.
- **Solo datos públicos** (Ley 29733 / 27806).

## Próximo paso sugerido

1. **Cruce masivo locadores ↔ planilla por DNI** (hoy 0 por DNI: la planilla del PTE no trae DNI). Con el monto mensual ya calculado,
   la señal de doble percepción es comparable con el sueldo de planilla.
2. **Presupuesto MEF por entidad** para el ratio gasto vs. personal.
3. **Re-barrido mensual programado** de planilla (launchd, día 10) con `barrido_paralelo.sh` + `cerrar_barrido.sh --esperar`.
