import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { api, type FolderImportEntry } from '@/lib/api';
import { fmtClock, fmtDate } from '@/lib/format';
import { refreshFolderImports, setFolderImports, useFolderImports } from '@/hooks/use-folder-imports';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const STATUS_DISPLAY = {
  imported: { labelKey: 'folderImport.statusImported', className: 'text-green-700 dark:text-green-400' },
  duplicate: { labelKey: 'folderImport.statusDuplicate', className: 'text-muted-foreground' },
  failed: { labelKey: 'folderImport.statusFailed', className: 'text-red-700 dark:text-red-400' },
} as const;

function FolderImportRow({ entry }: { entry: FolderImportEntry }) {
  const { t: ts } = useTranslation('settings');
  const status = STATUS_DISPLAY[entry.status];
  return (
    <li className="py-2 text-sm">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="text-xs text-muted-foreground tabular-nums">{fmtDate(entry.at)} {fmtClock(entry.at)}</span>
        <span className={`font-medium ${status.className}`}>{ts(status.labelKey)}</span>
        <span className="min-w-0 break-all">{entry.filename}</span>
        {entry.activity_id !== null && (
          <Link
            to={`/${entry.is_ride ? 'activities' : 'workouts'}/${entry.activity_id}`}
            className="text-xs text-primary-strong underline underline-offset-2"
          >
            {ts('folderImport.open')}
          </Link>
        )}
      </div>
      {entry.status === 'failed' && (
        <p className="mt-1 text-xs text-muted-foreground">{entry.message ?? ts('folderImport.unreadable')}</p>
      )}
    </li>
  );
}

export function FolderImportCard() {
  const { t: ts } = useTranslation('settings');
  const overview = useFolderImports();
  const [hasError, setHasError] = useState(false);

  useEffect(() => { refreshFolderImports(); }, []);

  // Ohne Einträge ausblenden: Bei Docker gibt es keinen Ordner-Import, eine leere Karte würde ihn versprechen
  if (!overview || overview.recent.length === 0) return null;

  const { recent, open_failures: openFailures } = overview;
  // Offene Fehler immer zeigen, auch wenn sie aus den letzten Einträgen herausgerutscht sind
  const olderFailures = openFailures.filter(failure => !recent.some(entry => entry.at === failure.at));

  async function acknowledge() {
    setHasError(false);
    try {
      setFolderImports(await api.acknowledgeFolderImports(openFailures[0].at));
    } catch {
      setHasError(true);
    }
  }

  return (
    <Card>
      <CardHeader className="border-b border-border pb-3">
        <CardTitle className="text-sm font-semibold">{ts('folderImport.title')}</CardTitle>
        <p className="text-xs text-muted-foreground">{ts('folderImport.subtitle')}</p>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        {openFailures.length > 0 && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm">
            <span className="min-w-0 flex-1 basis-60">{ts('folderImport.failedHint')}</span>
            <button
              type="button"
              onClick={acknowledge}
              className="cursor-pointer rounded-md border border-input bg-background px-3 py-1.5 text-sm font-medium transition-colors hover:bg-muted"
            >
              {ts('folderImport.acknowledge')}
            </button>
            {hasError && <span className="text-red-700 dark:text-red-400">{ts('folderImport.acknowledgeFailed')}</span>}
          </div>
        )}
        <ul className="max-h-80 divide-y divide-border overflow-y-auto">
          {[...recent, ...olderFailures].map(entry => (
            <FolderImportRow key={`${entry.at}-${entry.filename}`} entry={entry} />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
