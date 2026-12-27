import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '@/lib/api';
import { APP_VERSION } from '@/lib/version';
import { setUpdateStatus, useUpdateStatus } from '@/hooks/use-update-check';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

export function UpdateCheckCard() {
  const { t: ts } = useTranslation('settings');
  const status = useUpdateStatus();
  // null = noch nicht geladen
  const [isEnabled, setIsEnabled] = useState<boolean | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    api.getSettings().then(res => { if (!ignore) setIsEnabled(res.update_check_enabled === 1); }).catch(() => {});
    return () => { ignore = true; };
  }, []);

  async function toggle(enabled: boolean) {
    setIsBusy(true);
    setError(null);
    try {
      await api.saveSettings({ update_check_enabled: enabled ? 1 : 0 });
      setIsEnabled(enabled);
      setUpdateStatus(await api.updateStatus());
    } catch {
      setError(ts('common.saveFailed'));
    } finally {
      setIsBusy(false);
    }
  }

  async function checkNow() {
    setIsBusy(true);
    setError(null);
    try {
      setUpdateStatus(await api.checkForUpdate());
    } catch {
      setError(ts('updateCheck.failed'));
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader className="border-b border-border pb-3">
        <CardTitle className="text-sm font-semibold">{ts('updateCheck.title')}</CardTitle>
        <p className="text-xs text-muted-foreground">{ts('updateCheck.subtitle')}</p>
      </CardHeader>
      <CardContent className="pt-5 space-y-4">
        <label className="flex items-center gap-2.5 text-sm cursor-pointer select-none">
          <input
            type="checkbox"
            checked={isEnabled ?? false}
            disabled={isEnabled === null || isBusy}
            onChange={e => toggle(e.target.checked)}
            className="accent-primary h-4 w-4"
          />
          <span className="font-medium">{ts('updateCheck.enableLabel')}</span>
        </label>

        {status?.update_available && status.url ? (
          <p className="text-sm">
            <a href={status.url} target="_blank" rel="noreferrer" className="text-primary-strong underline">
              {ts('updateCheck.available', { version: status.latest })}
            </a>
          </p>
        ) : status?.latest ? (
          <p className="text-sm text-muted-foreground">{ts('updateCheck.upToDate', { version: APP_VERSION })}</p>
        ) : null}
        {error && <p className="text-sm text-red-500">{error}</p>}

        <button
          onClick={checkNow}
          disabled={isBusy}
          className="rounded-md px-5 py-2 text-sm font-medium border border-border hover:bg-muted disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
        >
          {isBusy ? ts('updateCheck.checking') : ts('updateCheck.checkNow')}
        </button>
      </CardContent>
    </Card>
  );
}
