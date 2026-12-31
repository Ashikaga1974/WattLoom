import { useEffect, useSyncExternalStore } from 'react';
import { api, type FolderImportOverview } from '@/lib/api';

const REFRESH_INTERVAL_MS = 60_000;

// Gemeinsamer Stand für Banner und Import-Seite: "Verstanden" soll das Banner sofort ausblenden.
let overview: FolderImportOverview | null = null;
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function setFolderImports(next: FolderImportOverview) {
  overview = next;
  listeners.forEach(listener => listener());
}

export function useFolderImports(): FolderImportOverview | null {
  return useSyncExternalStore(subscribe, () => overview);
}

export function refreshFolderImports() {
  api.folderImports().then(setFolderImports).catch(() => {});
}

// Nur einmal einbinden (Banner). Der Ordner-Import läuft ohne Zutun im Hintergrund, deshalb
// regelmäßig nachfragen und zusätzlich, sobald das Fenster wieder in den Vordergrund kommt.
export function usePollFolderImports() {
  useEffect(() => {
    refreshFolderImports();
    const timer = setInterval(refreshFolderImports, REFRESH_INTERVAL_MS);
    window.addEventListener('focus', refreshFolderImports);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', refreshFolderImports);
    };
  }, []);
}
