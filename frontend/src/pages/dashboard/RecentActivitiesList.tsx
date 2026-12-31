import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

import type { Activity, OtherActivity } from '@/lib/api';
import { fmtKm, fmtDate, fmtSpeed, fmtTime, fmtWeekday } from '@/lib/format';
import { rideTitle, workoutTitle } from '@/lib/activity-display';
import { Skeleton } from '@/components/ui/skeleton';

const MAX_ENTRIES = 5;

interface RecentEntry {
  key: string;
  href: string;
  title: string;
  date: string;
  value: string;
  detail: string | null;
}

export function RecentActivitiesList({ activities, workouts, loading }: { activities: Activity[]; workouts: OtherActivity[]; loading: boolean }) {
  const { t } = useTranslation(['dashboard', 'common']);

  const rideEntries: RecentEntry[] = activities.map(a => ({
    key: `ride-${a.id}`,
    href: `/activities/${a.id}`,
    title: rideTitle(a, t),
    date: a.start_date,
    value: `${fmtKm(a.distance_m)} km`,
    detail: a.avg_speed_ms ? `${fmtSpeed(a.avg_speed_ms)} km/h` : null,
  }));
  const workoutEntries: RecentEntry[] = workouts.map(w => ({
    key: `workout-${w.id}`,
    href: `/workouts/${w.id}`,
    title: workoutTitle(w, t),
    date: w.start_date_local,
    value: fmtTime(w.moving_time_s),
    detail: t(`common:sport.${w.sport_type}`, { defaultValue: w.sport_type }),
  }));
  // Beide Quellen liefern UTC-ISO-Strings, daher genügt der Zeichenkettenvergleich
  const entries = [...rideEntries, ...workoutEntries]
    .sort((a, b) => b.date.localeCompare(a.date))
    .slice(0, MAX_ENTRIES);

  return (
    <section>
      <h2 className="text-[11px] font-bold uppercase tracking-widest text-muted-foreground mb-3 px-1">
        {t('recent.title')}
      </h2>
      {loading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-16 w-full rounded-xl" />
          ))}
        </div>
      ) : (
        <div className="space-y-1.5">
          {entries.map((entry, i) => (
            <Link
              key={entry.key}
              to={entry.href}
              className="flex items-center gap-3 rounded-xl border border-border bg-card px-3 py-3 hover:bg-muted transition-all duration-200 hover:border-primary/40 group"
            >
              {/* farbige Akzent-Linie – leichte Variation über die 5 Einträge */}
              <div
                className="w-1 h-9 rounded-full shrink-0 transition-opacity duration-200 opacity-50 group-hover:opacity-90"
                style={{ background: `hsl(${220 - i * 28},75%,55%)` }}
              />
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-sm leading-snug truncate group-hover:text-primary-strong transition-colors">
                  {entry.title}
                </p>
                <p className="text-xs text-muted-foreground">
                  {fmtWeekday(entry.date)}, {fmtDate(entry.date)}
                </p>
              </div>
              <div className="text-right shrink-0">
                <p className="font-bold text-sm tabular-nums">{entry.value}</p>
                {entry.detail && (
                  <p className="text-xs text-muted-foreground tabular-nums">{entry.detail}</p>
                )}
              </div>
            </Link>
          ))}
          {entries.length === 0 && (
            <p className="text-sm text-muted-foreground px-1">{t('recent.empty')}</p>
          )}
          <Link to="/activities" className="block pt-1 px-1 text-xs text-primary-strong hover:underline">
            {t('recent.viewAll')}
          </Link>
        </div>
      )}
    </section>
  );
}
