import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useFolderImports, usePollFolderImports } from '@/hooks/use-folder-imports';

// Ordner-Importe laufen unbemerkt im Hintergrund – ohne Hinweis fehlt eine Fahrt, ohne dass es auffällt
export function FolderImportBanner() {
  const { t } = useTranslation('common');
  usePollFolderImports();
  const failureCount = useFolderImports()?.open_failures.length ?? 0;
  if (failureCount === 0) return null;
  return (
    <div role="status" className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 border-b border-destructive/30 bg-destructive/10 px-4 py-2 text-sm">
      <span>{t('folderImportBanner.text', { number: failureCount })}</span>
      <Link to="/import" className="font-medium underline underline-offset-4">
        {t('folderImportBanner.details')}
      </Link>
    </div>
  );
}
