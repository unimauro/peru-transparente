import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { staticData } from "@/lib/api";
import { fmt, Empty, Pagination, SectionTitle, FuenteLink, usePaged } from "@/components/ui";

type Estado = "con_datos" | "sin_datos" | "compartida" | "pendiente";
interface Ent {
  id: string; nombre: string; tipo: string; estado: Estado; url: string; comparte_con?: string | null;
  servidores?: number; regimenes?: Record<string, number>; solo_cas?: boolean; periodo?: string;
  meses_atraso?: number; capturado?: string; barrido_incompleto?: boolean;
}
interface Tipo { tipo: string; total: number; con_datos: number; sin_datos: number; compartida: number; pendiente: number; solo_cas: number; atrasada: number }
interface Cob {
  meta: { generado: string; periodo_referencia: string; nota: string };
  resumen: {
    entidades: number; con_datos: number; sin_datos: number; compartida: number; pendiente: number;
    solo_cas: number; atrasadas_3m: number; al_dia: number; servidores_pte: number;
    airhsp_activos_gn_gr?: number | null; airhsp_periodo?: string | null;
  };
  por_tipo: Tipo[]; entidades: Ent[];
}

const FILTROS = [
  ["sin_datos", "No publican personal"],
  ["solo_cas", "Solo publican CAS"],
  ["atraso", "Con 3+ meses de atraso"],
  ["todas", "Todas"],
] as const;
type Filtro = (typeof FILTROS)[number][0];

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"];
const mesLargo = (p?: string) => {
  if (!p) return "—";
  const [a, m] = p.split("-").map(Number);
  return m >= 1 && m <= 12 ? `${MESES[m - 1]} ${a}` : p;
};
const ESTADO: Record<Estado, [string, string]> = {
  con_datos: ["publica", "text-accent-cyan"],
  sin_datos: ["no publica", "text-peru-redsoft"],
  compartida: ["planilla compartida", "text-ink-mute"],
  pendiente: ["sin barrer", "text-ink-faint"],
};

/** Barra apilada por tipo: publica / no publica / compartida o pendiente. */
function BarraTipo({ t }: { t: Tipo }) {
  const pct = (x: number) => `${(x / Math.max(t.total, 1)) * 100}%`;
  return (
    <div className="py-2">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="truncate text-ink-soft">{t.tipo}</span>
        <span className="tabular shrink-0 text-xs text-ink-mute">
          <b className="text-ink">{Math.round((t.con_datos / Math.max(t.total, 1)) * 100)} %</b> publica · {fmt.format(t.total)}
        </span>
      </div>
      <div className="mt-1.5 flex h-2.5 overflow-hidden rounded-full bg-surface/[0.06]" role="img"
        aria-label={`${t.tipo}: ${t.con_datos} publican, ${t.sin_datos} no publican, de ${t.total}`}>
        <div className="bg-accent-cyan" style={{ width: pct(t.con_datos) }} />
        <div className="bg-peru-red/70" style={{ width: pct(t.sin_datos) }} />
        <div className="bg-ink-faint/50" style={{ width: pct(t.compartida + t.pendiente) }} />
      </div>
    </div>
  );
}

export function Cobertura() {
  const [d, setD] = useState<Cob | null>(null);
  const [error, setError] = useState(false);
  const [filtro, setFiltro] = useState<Filtro>("sin_datos");
  const [tipo, setTipo] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    staticData.cobertura().then((x) => setD(x as Cob)).catch(() => setError(true));
  }, []);

  const lista = useMemo(() => {
    if (!d) return [];
    const nq = q.trim().toLowerCase();
    return d.entidades
      .filter((e) =>
        filtro === "todas" ? true
          : filtro === "sin_datos" ? e.estado === "sin_datos"
          : filtro === "solo_cas" ? !!e.solo_cas
          : (e.meses_atraso ?? 0) >= 3)
      .filter((e) => !tipo || e.tipo === tipo)
      .filter((e) => !nq || e.nombre.toLowerCase().includes(nq))
      .sort((a, b) => filtro === "atraso" ? (b.meses_atraso ?? 0) - (a.meses_atraso ?? 0) : a.nombre.localeCompare(b.nombre, "es"));
  }, [d, filtro, tipo, q]);
  const pg = usePaged(lista, 40, `${filtro}|${tipo}|${q}`);

  if (error) return <div className="mx-auto max-w-5xl px-4 py-10"><Empty>No se pudo cargar el tablero de cobertura.</Empty></div>;
  if (!d) return <div className="mx-auto max-w-5xl px-4 py-10"><Empty>Cargando cobertura…</Empty></div>;
  const r = d.resumen;
  const pctNo = Math.round((r.sin_datos / Math.max(r.entidades, 1)) * 100);

  return (
    <div className="mx-auto max-w-5xl px-4 py-10">
      <div className="chip mb-3">Transparencia de la transparencia</div>
      <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">¿Quién publica su planilla?</h1>
      <p className="mt-3 max-w-2xl text-ink-soft">
        Toda entidad debe publicar su personal en el Portal de Transparencia Estándar. Este tablero mide qué hace
        cada una: si publica, qué regímenes incluye y con cuánto atraso. Referencia: {mesLargo(d.meta.periodo_referencia)}.
      </p>

      <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="glass p-4">
          <div className="display text-3xl text-peru-redsoft">{fmt.format(r.sin_datos)}</div>
          <div className="mt-1 text-xs text-ink-mute">entidades sin personal publicado, el {pctNo} % del catálogo</div>
        </div>
        <div className="glass p-4">
          <div className="display text-3xl text-accent-cyan">{fmt.format(r.con_datos)}</div>
          <div className="mt-1 text-xs text-ink-mute">publican, con {fmt.format(r.servidores_pte)} servidores</div>
        </div>
        <div className="glass p-4">
          <div className="display text-3xl text-ink">{fmt.format(r.solo_cas)}</div>
          <div className="mt-1 text-xs text-ink-mute">publican solo CAS, sin régimen 276 ni 728</div>
        </div>
        <div className="glass p-4">
          <div className="display text-3xl text-oro">{fmt.format(r.atrasadas_3m)}</div>
          <div className="mt-1 text-xs text-ink-mute">con su último mes 3 o más meses atrás</div>
        </div>
      </div>
      {r.airhsp_activos_gn_gr ? (
        <p className="mt-4 max-w-3xl text-sm text-ink-mute">
          Escala: el MEF registra {fmt.format(r.airhsp_activos_gn_gr)} plazas activas del Gobierno Nacional y Regional
          en el AIRHSP{r.airhsp_periodo ? ` (${r.airhsp_periodo})` : ""}, sin nombres. El PTE es la única fuente con nombre
          y cargo; sus cifras no son comparables uno a uno porque el PTE incluye municipalidades y el AIRHSP no.
        </p>
      ) : null}

      <div className="glass mt-8 p-6">
        <SectionTitle kicker="Por tipo de entidad">Quién publica, quién no</SectionTitle>
        <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-mute">
          <span><span className="text-accent-cyan">●</span> publica</span>
          <span><span className="text-peru-red">●</span> no publica</span>
          <span><span className="text-ink-faint">●</span> compartida o sin barrer</span>
        </div>
        <div className="grid gap-x-8 sm:grid-cols-2">
          {d.por_tipo.map((t) => <BarraTipo key={t.tipo} t={t} />)}
        </div>
      </div>

      <section className="mt-10">
        <SectionTitle kicker="Entidad por entidad">Buscar y filtrar</SectionTitle>
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Filtro">
          {FILTROS.map(([k, label]) => (
            <button key={k} type="button" role="tab" aria-selected={filtro === k} onClick={() => setFiltro(k)}
              className={filtro === k ? "btn-primary px-3 py-1.5 text-sm" : "btn-ghost px-3 py-1.5 text-sm"}>
              {label}
            </button>
          ))}
        </div>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nombre de la entidad…" aria-label="Buscar entidad"
            className="w-full rounded-xl border border-surface/10 bg-surface/[0.04] px-4 py-2.5 text-base text-ink placeholder:text-ink-faint focus:border-accent-blue/60 focus:outline-none sm:text-sm" />
          <select value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo de entidad"
            className="rounded-xl border border-surface/10 bg-surface/[0.04] px-3 py-2.5 text-base text-ink sm:w-64 sm:text-sm">
            <option value="">Todos los tipos</option>
            {d.por_tipo.map((t) => <option key={t.tipo} value={t.tipo}>{t.tipo}</option>)}
          </select>
        </div>

        <ul className="mt-4 divide-y divide-surface/[0.08] border-y border-surface/[0.08]">
          {pg.slice.map((e) => {
            const [etq, color] = ESTADO[e.estado] ?? ESTADO.pendiente;
            return (
              <li key={e.id} className="grid gap-1 py-3 sm:grid-cols-[1fr,auto] sm:items-baseline sm:gap-4">
                <div className="min-w-0">
                  {e.estado === "con_datos"
                    ? <Link to={`/entidad/${e.id}`} className="font-medium text-ink hover:underline">{e.nombre}</Link>
                    : <span className="font-medium text-ink">{e.nombre}</span>}
                  <div className="mt-0.5 text-xs text-ink-mute">
                    {e.tipo} · <span className={color}>{etq}</span>
                    {e.estado === "con_datos" && (
                      <>
                        {" "}· último mes {mesLargo(e.periodo)}
                        {(e.meses_atraso ?? 0) > 0 && <span className="text-oro"> ({e.meses_atraso} m de atraso)</span>}
                        {" "}· {fmt.format(e.servidores ?? 0)} servidores
                        {e.regimenes && <> · {Object.keys(e.regimenes).join(", ")}</>}
                        {e.barrido_incompleto && <span className="text-ink-faint"> · barrido incompleto</span>}
                      </>
                    )}
                  </div>
                </div>
                <FuenteLink url={e.url} className="text-xs text-accent-blue hover:underline">Ver en el PTE ↗</FuenteLink>
              </li>
            );
          })}
        </ul>
        {pg.total === 0 && <p className="py-6 text-sm text-ink-mute">Ninguna entidad coincide con el filtro.</p>}
        <Pagination page={pg.page} pages={pg.pages} setPage={pg.setPage} total={pg.total} />
      </section>

      <p className="mt-8 max-w-3xl border-t border-surface/[0.08] pt-4 text-xs text-ink-faint">
        {d.meta.nota} "Planilla compartida": el PTE devuelve para esa entidad exactamente la misma planilla que otra,
        y se cuenta una sola vez. Generado el {new Date(d.meta.generado).toLocaleDateString("es-PE")}.
      </p>
    </div>
  );
}
