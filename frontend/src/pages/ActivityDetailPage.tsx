import { useEffect, useState, useRef, useCallback, lazy, Suspense } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from 'recharts';
import type { TooltipPayloadEntry } from 'recharts';

import { api, type ActivityDetail, type TrackPoint, type ActivityZones, type SimilarActivity } from '@/lib/api';
import { fmtKm, fmtTime, fmtDate, fmtSpeed, fmtHm } from '@/lib/format';
import { rideTitle } from '@/lib/activity-display';
import { useConfig } from '@/lib/config-context';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { ChartTooltip } from '@/components/ui/chart-tooltip';

import type { SetHoverFn } from '@/components/LeafletMap';

// Leaflet dynamisch laden (kein SSR-Problem, kein Bundle-Bloat)
const LeafletMap = lazy(() => import('@/components/LeafletMap'));

// --- Hilfsfunktionen ---

function StatTile({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <Card size="sm">
      <CardContent>
        <p className="text-xs text-muted-foreground uppercase tracking-wider">{label}</p>
        <p className="text-2xl font-bold mt-1 text-foreground">{value}</p>
        {sub && <p className="text-xs text-muted-foreground mt-0.5">{sub}</p>}
      </CardContent>
    </Card>
  );
}

function StatTileSecondary({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <Card size="sm">
      <CardContent>
        <p className="text-xs text-muted-foreground uppercase tracking-wider">{label}</p>
        <p className="text-xl font-semibold mt-1 text-foreground">{value}</p>
        {sub && <p className="text-xs text-muted-foreground mt-0.5">{sub}</p>}
      </CardContent>
    </Card>
  );
}

// --- Zonen-Balken ---

function ZoneBar({ label, pct, color, seconds }: { label: string; pct: number; color: string; seconds: number }) {
  return (
    <div className="flex items-center gap-3">
      <span className="w-16 text-xs text-muted-foreground shrink-0">{label}</span>
      <div className="flex-1 h-4 bg-muted rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-all"
          style={{ width: `${Math.max(pct, pct > 0 ? 2 : 0)}%`, background: color }}
        />
      </div>
      <span className="w-12 text-xs text-muted-foreground text-right shrink-0">
        {fmtTime(seconds)}
      </span>
      <span className="w-10 text-xs text-muted-foreground text-right shrink-0">
        {pct.toFixed(0)}%
      </span>
    </div>
  );
}

// --- Höhen-/Speed-Profil ---

type HoverFn = (pt: { lat: number; lon: number } | null) => void;

// Custom Tooltips für die Profil-Charts

function ElevationTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.elevation'), value: d?.alt != null ? `${d.alt} m` : null }]}
    />
  );
}

function HRTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.heartRate'), value: d?.hr != null ? `${d.hr} bpm` : null, color: '#ef4444' }]}
    />
  );
}

function CadenceTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.cadence'), value: d?.cadence != null ? `${d.cadence} rpm` : null, color: '#f59e0b' }]}
    />
  );
}

function GradeTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.grade'), value: d?.grade != null ? `${d.grade} %` : null, color: '#f97316' }]}
    />
  );
}

function TempTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.temp'), value: d?.temp != null ? `${d.temp} °C` : null, color: '#14b8a6' }]}
    />
  );
}

function SpeedTooltip({ active, payload }: { active?: boolean; payload?: readonly TooltipPayloadEntry[] }) {
  const { t } = useTranslation('activitydetail');
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload;
  return (
    <ChartTooltip
      active={active}
      label={d?.dist != null ? `${d.dist} km` : undefined}
      rows={[{ label: t('charts.tooltip.speed'), value: d?.speed != null ? `${d.speed} km/h` : null }]}
    />
  );
}

function closestTrackPointIdx(points: TrackPoint[], lat: number, lon: number): number {
  let bestIdx = 0;
  let bestDist = Infinity;
  const cosLat = Math.cos(lat * Math.PI / 180);
  for (let i = 0; i < points.length; i++) {
    const p = points[i];
    if (p.lat == null || p.lon == null) continue;
    const dLat = p.lat - lat;
    const dLon = (p.lon - lon) * cosLat;
    const d = dLat * dLat + dLon * dLon;
    if (d < bestDist) { bestDist = d; bestIdx = i; }
  }
  return bestIdx;
}

function buildChartHoverHandlers(
  data: { origIdx: number }[],
  points: TrackPoint[],
  onHover?: HoverFn
) {
  function handleMouseMove(e: { activeTooltipIndex?: number | string | null }) {
    if (!onHover || e.activeTooltipIndex == null) return;
    const idx = Number(e.activeTooltipIndex);
    const pt = points[data[idx]?.origIdx];
    if (pt?.lat != null && pt?.lon != null) onHover({ lat: pt.lat, lon: pt.lon });
  }
  function handleMouseLeave() { onHover?.(null); }
  return { handleMouseMove, handleMouseLeave };
}

function ElevationChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.altitude_m != null && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    alt: Math.round(p.altitude_m!),
    origIdx: i,
  }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.elevationTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            <linearGradient id="elevGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="var(--primary-strong)" stopOpacity={0.4} />
              <stop offset="95%" stopColor="var(--primary-strong)" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<ElevationTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="var(--primary-strong)" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="alt" stroke="var(--primary-strong)" fill="url(#elevGrad)" strokeWidth={1.5} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function HRChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.hr != null && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    hr: Math.round(p.hr!),
    origIdx: i,
  }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.heartRateTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            <linearGradient id="hrGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#ef4444" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#ef4444" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<HRTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="#ef4444" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="hr" stroke="#ef4444" fill="url(#hrGrad)" strokeWidth={1.5} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function CadenceChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  // cadence == 0 sind Stillstandsphasen (Ampel, Pause) – würden die Linie sonst auf 0 ziehen
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.cadence != null && p.cadence > 0 && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    cadence: Math.round(p.cadence!),
    origIdx: i,
  }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.cadenceTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            <linearGradient id="cadenceGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<CadenceTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="#f59e0b" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="cadence" stroke="#f59e0b" fill="url(#cadenceGrad)" strokeWidth={1.5} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function GradeChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.grade_pct != null && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    grade: Math.round(p.grade_pct! * 10) / 10,
    origIdx: i,
  }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.gradeTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            <linearGradient id="gradeGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f97316" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#f97316" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<GradeTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="#f97316" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="grade" stroke="#f97316" fill="url(#gradeGrad)" strokeWidth={1.5} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function TempChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.temp_c != null && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    temp: Math.round(p.temp_c! * 10) / 10,
    origIdx: i,
  }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.tempTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            <linearGradient id="tempGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#14b8a6" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#14b8a6" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<TempTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="#14b8a6" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="temp" stroke="#14b8a6" fill="url(#tempGrad)" strokeWidth={1.5} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// Gleiche Formel wie LeafletMap: grün(120)=langsam → rot(0)=schnell
function speedHue(kmh: number, minSpd: number, maxSpd: number): string {
  const t = maxSpd > minSpd ? Math.max(0, Math.min(1, (kmh - minSpd) / (maxSpd - minSpd))) : 0;
  return `hsl(${Math.round(120 - t * 120)},90%,50%)`;
}

function SpeedChart({ points, onHover, activeDist }: { points: TrackPoint[]; onHover?: HoverFn; activeDist?: number | null }) {
  const { t } = useTranslation('activitydetail');
  const { chart_height_mini } = useConfig();
  const valid = points.map((p, i) => ({ p, i })).filter(({ p }) => p.speed_ms != null && p.speed_ms > 0 && p.distance_m != null);
  if (valid.length < 2) return null;

  const data = valid.map(({ p, i }) => ({
    dist: Math.round((p.distance_m! / 1000) * 10) / 10,
    speed: Math.round(p.speed_ms! * 3.6 * 10) / 10,
    origIdx: i,
  }));

  // Loop statt Spread-Operator: bei vielen Track-Punkten würde ...speeds den Call-Stack sprengen
  let minSpd = Infinity, maxSpd = -Infinity;
  for (const d of data) { if (d.speed < minSpd) minSpd = d.speed; if (d.speed > maxSpd) maxSpd = d.speed; }
  const maxDist = data[data.length - 1].dist;

  // Max. 80 Gradient-Stops – mehr wäre DOM-Overhead ohne sichtbaren Gewinn
  const stride = Math.max(1, Math.floor(data.length / 80));
  const stops = data
    .filter((_, i) => i % stride === 0 || i === data.length - 1)
    .map(d => ({
      offset: maxDist > 0 ? `${((d.dist / maxDist) * 100).toFixed(1)}%` : '0%',
      color: speedHue(d.speed, minSpd, maxSpd),
    }));

  const { handleMouseMove, handleMouseLeave } = buildChartHoverHandlers(data, points, onHover);

  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">{t('charts.speedTitle')}</p>
      <ResponsiveContainer width="100%" height={chart_height_mini}>
        <AreaChart data={data} margin={{ top: 0, right: 0, left: -30, bottom: 0 }}
          syncId="ap" syncMethod="value"
          onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave}>
          <defs>
            {/* horizontaler Gradient entlang der Distanzachse – gleiche Farbskala wie die Map */}
            <linearGradient id="speedLineGrad" x1="0" x2="1" y1="0" y2="0">
              {stops.map((s, i) => <stop key={i} offset={s.offset} stopColor={s.color} />)}
            </linearGradient>
            <linearGradient id="speedAreaGrad" x1="0" x2="1" y1="0" y2="0">
              {stops.map((s, i) => <stop key={i} offset={s.offset} stopColor={s.color} stopOpacity={0.18} />)}
            </linearGradient>
          </defs>
          <XAxis dataKey="dist" type="number" domain={[0, 'dataMax']} hide />
          <YAxis tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }} axisLine={false} tickLine={false} />
          <Tooltip content={<SpeedTooltip />} />
          {activeDist != null && (
            <ReferenceLine x={activeDist} stroke="var(--primary-strong)" strokeWidth={1.5} strokeDasharray="4 2" />
          )}
          <Area type="monotone" dataKey="speed" stroke="url(#speedLineGrad)" fill="url(#speedAreaGrad)" strokeWidth={2} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// --- Leaflet-Map-Wrapper (in eigener Datei wegen lazy import) ---
// Wird als separates Component exportiert in components/LeafletMap.tsx
// Hier nur die Fallback-Ausgabe im Suspense

// Windrichtung in Grad → Kompass-Label + Unicode-Pfeil (woher der Wind kommt)
const COMPASS = ['N', 'NO', 'O', 'SO', 'S', 'SW', 'W', 'NW'];
const ARROWS  = ['↓', '↙', '←', '↖', '↑', '↗', '→', '↘'];

function windLabel(deg: number): string {
  return COMPASS[Math.round(deg / 45) % 8];
}
function windArrow(deg: number): string {
  return ARROWS[Math.round(deg / 45) % 8];
}

// Lädt Aktivität, Medien, ähnliche Fahrten und (falls vorhanden) den Track – bewusst ohne
// State-Zugriff, damit der Effect das Ergebnis per .then übernehmen und veraltete Antworten
// (Wechsel zu einer ähnlichen Aktivität) verwerfen kann.
async function fetchActivityBundle(activityId: number, trackSimplifyM: number) {
  const activity = await api.activity(activityId);
  const [media, similar, track] = await Promise.all([
    api.activityMedia(activityId),
    api.similarActivities(activityId),
    activity.has_track ? api.activityTrack(activityId, trackSimplifyM) : Promise.resolve(null),
  ]);
  return { activity, mediaFiles: media.files, similar: similar.similar, trackPoints: track?.points ?? null };
}

// --- Hauptseite ---

export default function ActivityDetailPage() {
  const { t } = useTranslation(['activitydetail', 'common']);
  const { id } = useParams<{ id: string }>();
  const activityId = Number(id);
  const config = useConfig();

  const [activity, setActivity] = useState<ActivityDetail | null>(null);
  const [trackPoints, setTrackPoints] = useState<TrackPoint[]>([]);
  const [zones, setZones] = useState<ActivityZones | null>(null);
  const [mediaFiles, setMediaFiles] = useState<string[]>([]);
  const [similar, setSimilar] = useState<SimilarActivity[]>([]);
  // ID der zuletzt geladenen Aktivität – loading wird daraus abgeleitet statt synchron im Effect gesetzt
  const [loadedId, setLoadedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeDistKm, setActiveDistKm] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [weightKg, setWeightKg] = useState<number | null>(null);
  const navigate = useNavigate();

  // Segment-Markierungsflow: zwei Klicks auf der Karte (Start/Ende), dann Name eingeben.
  const [segmentMode, setSegmentMode] = useState<'idle' | 'pick-start' | 'pick-end' | 'confirm'>('idle');
  const [segmentStart, setSegmentStart] = useState<number | null>(null); // distance_m
  const [segmentEnd, setSegmentEnd] = useState<number | null>(null);     // distance_m
  const [segmentName, setSegmentName] = useState('');
  const [segmentSaving, setSegmentSaving] = useState(false);
  const [segmentError, setSegmentError] = useState<string | null>(null);
  const [segmentSavedId, setSegmentSavedId] = useState<number | null>(null);

  function resetSegmentFlow() {
    setSegmentMode('idle');
    setSegmentStart(null);
    setSegmentEnd(null);
    setSegmentName('');
    setSegmentError(null);
    setSegmentSavedId(null);
  }

  async function handleSaveSegment() {
    if (segmentStart == null || segmentEnd == null || !segmentName.trim()) return;
    setSegmentSaving(true);
    setSegmentError(null);
    try {
      const result = await api.createSegment({
        name: segmentName.trim(),
        activity_id: activityId,
        start_distance_m: Math.min(segmentStart, segmentEnd),
        end_distance_m: Math.max(segmentStart, segmentEnd),
      });
      setSegmentSavedId(result.id);
      setSegmentMode('idle');
    } catch (e) {
      setSegmentError(e instanceof Error ? e.message : String(e));
    } finally {
      setSegmentSaving(false);
    }
  }

  useEffect(() => {
    api.getSettings().then(s => setWeightKg(s.weight_kg)).catch(() => {});
  }, []);

  // setHoverFn wird von LeafletMap via onReady gesetzt und von den Charts direkt aufgerufen
  const setHoverFnRef = useRef<SetHoverFn | null>(null);
  const onMapReady = useCallback((fn: SetHoverFn) => { setHoverFnRef.current = fn; }, []);
  const onHover = useCallback((pt: { lat: number; lon: number } | null) => {
    setHoverFnRef.current?.(pt);
  }, []);

  // Refs statt Deps, damit onMapClick stabil bleibt und LeafletMap den Handler nicht neu bindet
  const trackPointsRef = useRef<TrackPoint[]>(trackPoints);
  const segmentModeRef = useRef(segmentMode);
  useEffect(() => {
    trackPointsRef.current = trackPoints;
    segmentModeRef.current = segmentMode;
  }, [trackPoints, segmentMode]);

  const onMapClick = useCallback((lat: number, lon: number) => {
    const pts = trackPointsRef.current;
    const idx = closestTrackPointIdx(pts, lat, lon);
    const pt = pts[idx];

    // Segment-Markierungsflow: erster Klick = Start, zweiter Klick = Ende, dann Namensabfrage.
    // Nutzt bewusst denselben Snap-auf-nächsten-Track-Punkt wie der normale Karten-Klick.
    if (segmentModeRef.current === 'pick-start' && pt?.distance_m != null) {
      setSegmentStart(pt.distance_m);
      setSegmentMode('pick-end');
    } else if (segmentModeRef.current === 'pick-end' && pt?.distance_m != null) {
      setSegmentEnd(pt.distance_m);
      setSegmentMode('confirm');
    }

    if (pt?.distance_m != null) {
      setActiveDistKm(Math.round(pt.distance_m / 100) / 10);
    }
    // Hover-Marker auf geklickten Punkt setzen (bleibt bis nächster Chart-Hover)
    if (pt?.lat != null && pt?.lon != null) {
      setHoverFnRef.current?.({ lat: pt.lat, lon: pt.lon });
    }
  }, []);

  useEffect(() => {
    if (!activityId) return;
    let ignore = false;
    fetchActivityBundle(activityId, config.track_simplify_m)
      .then(bundle => {
        if (ignore) return;
        setError(null);
        setActivity(bundle.activity);
        setMediaFiles(bundle.mediaFiles);
        setSimilar(bundle.similar);
        if (bundle.trackPoints) setTrackPoints(bundle.trackPoints);
        // Zonen nicht-blockierend nachladen
        api.activityZones(activityId)
          .then(z => { if (!ignore) setZones(z); })
          .catch(() => {/* Zonen optional */});
      })
      .catch(e => { if (!ignore) setError(e instanceof Error ? e.message : t('errors.loadFailed')); })
      .finally(() => { if (!ignore) setLoadedId(activityId); });
    return () => { ignore = true; };
  }, [activityId]);
  const loading = loadedId !== activityId;

  if (error) {
    return <p className="text-destructive text-sm">{error}</p>;
  }

  if (loading || !activity) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-80 w-full rounded-xl" />
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />)}
        </div>
      </div>
    );
  }

  async function handleDelete() {
    setDeleting(true);
    try {
      await api.deleteActivity(activityId);
      navigate('/activities');
    } catch (e) {
      setError(e instanceof Error ? e.message : t('errors.deleteFailed'));
      setDeleting(false);
      setConfirmDelete(false);
    }
  }

  const hasTrack = activity.has_track === 1;
  const hasElevation = trackPoints.some(p => p.altitude_m != null);
  const hasSpeed = trackPoints.some(p => p.speed_ms != null && p.speed_ms > 0);
  const hasHR = trackPoints.some(p => p.hr != null);
  const hasCadence = trackPoints.some(p => p.cadence != null && p.cadence > 0);
  const hasGrade = trackPoints.some(p => p.grade_pct != null);
  const hasTemp = trackPoints.some(p => p.temp_c != null);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center justify-between mb-1">
          <Link to="/activities" className="text-sm text-muted-foreground hover:text-primary-strong transition-colors">
            ← {t('common:nav.activities')}
          </Link>
          <div className="flex items-center gap-2">
            {hasTrack && (
              <Link
                to={`/route-comparison?ref=${activity.id}`}
                className="text-xs px-3 py-1 rounded-lg bg-primary text-primary-foreground hover:bg-primary/80 transition-colors"
              >
                {t('header.compareSimilar')}
              </Link>
            )}
            {hasTrack && segmentMode === 'idle' && (
              <button
                onClick={() => setSegmentMode('pick-start')}
                className="text-xs px-3 py-1 rounded-lg bg-muted text-foreground hover:bg-muted/80 transition-colors"
              >
                {t('segment.markButton')}
              </button>
            )}
            {confirmDelete ? (
              <span className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">{t('header.confirmDeleteQuestion')}</span>
                <button
                  onClick={handleDelete}
                  disabled={deleting}
                  className="text-xs px-3 py-1 rounded-lg bg-destructive text-destructive-foreground hover:bg-destructive/80 transition-colors disabled:opacity-50"
                >
                  {deleting ? t('header.deleting') : t('header.confirmDeleteYes')}
                </button>
                <button
                  onClick={() => setConfirmDelete(false)}
                  className="text-xs px-3 py-1 rounded-lg bg-muted text-muted-foreground hover:bg-muted/80 transition-colors"
                >
                  {t('common:actions.cancel')}
                </button>
              </span>
            ) : (
              <button
                onClick={() => setConfirmDelete(true)}
                className="text-xs px-3 py-1 rounded-lg border border-destructive text-destructive hover:bg-destructive hover:text-destructive-foreground transition-colors"
              >
                {t('common:actions.delete')}
              </button>
            )}
          </div>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">{rideTitle(activity, t)}</h1>
        <div className="flex items-center gap-2 mt-1">
          <p className="text-sm text-muted-foreground">{fmtDate(activity.start_date)}</p>
          <Badge variant="outline" className="text-xs">{activity.activity_type}</Badge>
          {activity.commute === 1 && <Badge variant="secondary" className="text-xs">{t('header.commuteBadge')}</Badge>}
          {activity.trainer === 1 && <Badge variant="secondary" className="text-xs">{t('header.trainerBadge')}</Badge>}
        </div>
      </div>

      {/* Segment-Markierungsflow */}
      {segmentMode === 'pick-start' && (
        <div className="flex items-center justify-between rounded-lg bg-muted px-4 py-2 text-sm">
          <span>{t('segment.pickStart')}</span>
          <button onClick={resetSegmentFlow} className="text-xs text-muted-foreground hover:text-foreground transition-colors">
            {t('common:actions.cancel')}
          </button>
        </div>
      )}
      {segmentMode === 'pick-end' && (
        <div className="flex items-center justify-between rounded-lg bg-muted px-4 py-2 text-sm">
          <span>{t('segment.pickEnd')}</span>
          <button onClick={resetSegmentFlow} className="text-xs text-muted-foreground hover:text-foreground transition-colors">
            {t('common:actions.cancel')}
          </button>
        </div>
      )}
      {segmentMode === 'confirm' && segmentStart != null && segmentEnd != null && (
        <div className="rounded-lg bg-muted px-4 py-3 space-y-2">
          <p className="text-sm text-muted-foreground">
            {t('segment.confirmDistance', { km: (Math.abs(segmentEnd - segmentStart) / 1000).toFixed(2) })}
          </p>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={segmentName}
              onChange={e => setSegmentName(e.target.value)}
              placeholder={t('segment.namePlaceholder')}
              className="flex-1 rounded-lg border border-border bg-background px-3 py-1.5 text-sm"
              autoFocus
            />
            <button
              onClick={handleSaveSegment}
              disabled={segmentSaving || !segmentName.trim()}
              className="text-xs px-3 py-1.5 rounded-lg bg-primary text-primary-foreground hover:bg-primary/80 transition-colors disabled:opacity-50"
            >
              {segmentSaving ? t('segment.saving') : t('segment.save')}
            </button>
            <button
              onClick={resetSegmentFlow}
              className="text-xs px-3 py-1.5 rounded-lg bg-background text-muted-foreground hover:bg-muted transition-colors"
            >
              {t('common:actions.cancel')}
            </button>
          </div>
          {segmentError && <p className="text-destructive text-xs">{segmentError}</p>}
        </div>
      )}
      {segmentSavedId != null && (
        <div className="flex items-center justify-between rounded-lg bg-primary/10 border border-primary/30 px-4 py-2 text-sm">
          <span>{t('segment.saved')}</span>
          <div className="flex items-center gap-3">
            <Link to={`/segments/${segmentSavedId}`} className="text-xs text-primary-strong hover:underline">
              {t('segment.viewSegment')}
            </Link>
            <button onClick={() => setSegmentSavedId(null)} className="text-xs text-muted-foreground hover:text-foreground transition-colors">
              {t('common:actions.close')}
            </button>
          </div>
        </div>
      )}

      {/* Karte */}
      {hasTrack && trackPoints.length > 0 && (
        <Suspense fallback={<Skeleton className="h-80 w-full rounded-xl" />}>
          <LeafletMap
            points={trackPoints}
            speedColorBuckets={config.speed_color_buckets}
            onReady={onMapReady}
            onPointClick={onMapClick}
          />
        </Suspense>
      )}

      {/* Höhen- und Speed-Profile */}
      {trackPoints.length > 1 && (hasElevation || hasSpeed || hasHR || hasCadence || hasGrade || hasTemp) && (
        <Card>
          <CardContent className="space-y-4">
            {hasElevation && <ElevationChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
            {hasSpeed && <SpeedChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
            {hasHR && <HRChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
            {hasCadence && <CadenceChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
            {hasGrade && <GradeChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
            {hasTemp && <TempChart points={trackPoints} onHover={onHover} activeDist={activeDistKm} />}
          </CardContent>
        </Card>
      )}

      {/* Zonen */}
      {zones && (zones.has_hr || zones.has_power) && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm font-semibold">{t('zones.title')}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {zones.has_hr && (
                <div className="space-y-2">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-3">
                    {t('zones.heartRate')}
                  </p>
                  {zones.hr_zones.map(z => (
                    <ZoneBar key={z.zone} label={t(`zones.zoneLabel.${z.code}`)} pct={z.pct} color={z.color} seconds={z.seconds} />
                  ))}
                </div>
              )}
              {zones.has_power && (
                <div className="space-y-2">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-3">
                    {t('zones.power')}
                  </p>
                  {zones.power_zones.map(z => (
                    <ZoneBar key={z.zone} label={t(`zones.zoneLabel.${z.code}`)} pct={z.pct} color={z.color} seconds={z.seconds} />
                  ))}
                </div>
              )}
            </div>
            {zones.hr_max && (
              <p className="text-xs text-muted-foreground mt-3">
                HRmax {zones.hr_max} bpm
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Hauptstats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatTile
          label={t('stats.distance')}
          value={`${(activity.distance_m / 1000).toFixed(2)} km`}
        />
        <StatTile
          label={t('stats.movingTime')}
          value={fmtHm(activity.moving_time_s)}
        />
        <StatTile
          label={t('stats.avgSpeed')}
          value={activity.avg_speed_ms ? `${fmtSpeed(activity.avg_speed_ms)} km/h` : '–'}
        />
        <StatTile
          label={t('stats.elevationGain')}
          value={activity.elevation_gain_m ? `${Math.round(activity.elevation_gain_m)} m` : '–'}
        />
      </div>

      {/* Sekundärstats */}
      {(activity.avg_hr || activity.avg_power_w || activity.est_avg_power_w ||
        activity.max_speed_ms || activity.calories ||
        activity.avg_cadence || activity.avg_temp_c) && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {activity.avg_hr && (
            <StatTileSecondary
              label={t('stats.avgHr')}
              value={`${Math.round(activity.avg_hr)} bpm`}
              sub={activity.max_hr ? `max ${activity.max_hr} bpm` : undefined}
            />
          )}
          {activity.avg_power_w && (
            <StatTileSecondary
              label={t('stats.avgPower')}
              value={`${Math.round(activity.avg_power_w)} W`}
              sub={activity.max_power_w ? `max ${Math.round(activity.max_power_w)} W` : undefined}
            />
          )}
          {/* Physikalische Leistungsschätzung (immer anzeigen wenn vorhanden) */}
          {activity.est_avg_power_w && (() => {
            const parts: string[] = [];
            if (activity.est_norm_power_w)
              parts.push(`NP ~${Math.round(activity.est_norm_power_w)} W`);
            if (weightKg && weightKg > 0)
              parts.push(`${(activity.est_avg_power_w / weightKg).toFixed(2)} W/kg`);
            return (
              <StatTileSecondary
                label={t('stats.estPower')}
                value={`~${Math.round(activity.est_avg_power_w)} W`}
                sub={parts.length > 0 ? parts.join(' · ') : undefined}
              />
            );
          })()}
          {activity.max_speed_ms && (
            <StatTileSecondary
              label={t('stats.maxSpeed')}
              value={`${fmtSpeed(activity.max_speed_ms)} km/h`}
            />
          )}
          {activity.avg_cadence && (
            <StatTileSecondary
              label={t('stats.avgCadence')}
              value={`${Math.round(activity.avg_cadence)} rpm`}
            />
          )}
          {activity.calories && (
            <StatTileSecondary
              label={t('stats.calories')}
              value={`${Math.round(activity.calories)} kcal`}
            />
          )}
          {activity.elevation_loss_m && (
            <StatTileSecondary
              label={t('stats.elevationLoss')}
              value={`${Math.round(activity.elevation_loss_m)} m`}
            />
          )}
          {activity.recovery_h != null && (
            <StatTileSecondary
              label={t('stats.recovery')}
              value={`~${activity.recovery_h} h`}
              sub={t('stats.recoverySub')}
            />
          )}
        </div>
      )}

      {/* Wetter */}
      {(activity.weather_temp_c != null || activity.weather_wind_ms != null) && (
        <Card size="sm">
          <CardContent>
            <p className="text-xs text-muted-foreground uppercase tracking-wider mb-2">{t('weather.title')}</p>
            <div className="flex flex-wrap gap-4 text-sm">
              {activity.weather_temp_c != null && (
                <span className="text-foreground font-medium">
                  {activity.weather_temp_c.toFixed(1)} °C
                </span>
              )}
              {activity.weather_wind_ms != null && (
                <span className="text-foreground font-medium">
                  {activity.weather_wind_deg != null ? (
                    <span className="mr-1 text-muted-foreground">{windArrow(activity.weather_wind_deg)} {windLabel(activity.weather_wind_deg)}</span>
                  ) : null}
                  {(activity.weather_wind_ms * 3.6).toFixed(1)} km/h
                </span>
              )}
              {activity.weather_precip_mm != null && activity.weather_precip_mm > 0 && (
                <span className="text-foreground font-medium">
                  {t('weather.rain', { value: activity.weather_precip_mm.toFixed(1) })}
                </span>
              )}
              {activity.weather_precip_mm === 0 && (
                <span className="text-muted-foreground text-xs">{t('weather.noRain')}</span>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Fotos */}
      {mediaFiles.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3">
            {t('media.title')}{' '}
            <span className="text-sm font-normal text-muted-foreground">({mediaFiles.length})</span>
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            {mediaFiles.map(file => (
              <a key={file} href={api.mediaUrl(file)} target="_blank" rel="noopener noreferrer">
                <img
                  src={api.mediaUrl(file)}
                  alt={file}
                  className="rounded-xl object-cover w-full aspect-square hover:opacity-90 transition-opacity border border-border"
                />
              </a>
            ))}
          </div>
        </section>
      )}

      {/* Ähnliche Rides */}
      {similar.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3">{t('similar.title')}</h2>
          <Card className="overflow-hidden p-0 gap-0">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-muted/50">
                    <th className="text-left px-4 py-2 font-medium text-muted-foreground text-xs">{t('similar.table.date')}</th>
                    <th className="text-left px-4 py-2 font-medium text-muted-foreground text-xs">{t('similar.table.name')}</th>
                    <th className="text-right px-4 py-2 font-medium text-muted-foreground text-xs">{t('similar.table.distance')}</th>
                    <th className="text-right px-4 py-2 font-medium text-muted-foreground text-xs">{t('similar.table.time')}</th>
                    <th className="text-right px-4 py-2 font-medium text-muted-foreground text-xs">km/h</th>
                    <th className="text-right px-4 py-2 font-medium text-muted-foreground text-xs hidden md:table-cell">HR</th>
                    <th className="text-right px-4 py-2 font-medium text-muted-foreground text-xs hidden md:table-cell">{t('similar.table.elevation')}</th>
                  </tr>
                </thead>
                <tbody>
                  {similar.map(act => (
                    <tr
                      key={act.id}
                      className="border-b border-border/50 hover:bg-muted/40 cursor-pointer transition-colors"
                      onClick={() => navigate(`/activities/${act.id}`)}
                    >
                      <td className="px-4 py-2 text-muted-foreground text-xs whitespace-nowrap">
                        {fmtDate(act.start_date)}
                      </td>
                      <td className="px-4 py-2 max-w-xs">
                        <span className="truncate block">{rideTitle(act, t)}</span>
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-xs">
                        {fmtKm(act.distance_m)} km
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-xs text-muted-foreground">
                        {fmtTime(act.moving_time_s)}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-xs">
                        {act.avg_speed_ms ? fmtSpeed(act.avg_speed_ms) : '–'}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-xs text-muted-foreground hidden md:table-cell">
                        {act.avg_hr ? Math.round(act.avg_hr) : '–'}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-xs text-muted-foreground hidden md:table-cell">
                        {act.elevation_gain_m ? Math.round(act.elevation_gain_m) : '–'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </section>
      )}
    </div>
  );
}
