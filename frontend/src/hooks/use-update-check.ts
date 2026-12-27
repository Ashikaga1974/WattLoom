import { useEffect, useSyncExternalStore } from 'react';
import { api, type UpdateStatus } from '@/lib/api';

// Gemeinsamer Stand für Sidebar und Einstellungen: "Jetzt prüfen" und der Schalter
// sollen sofort auch in der Sidebar wirken.
let status: UpdateStatus | null = null;
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function setUpdateStatus(next: UpdateStatus) {
  status = next;
  listeners.forEach(listener => listener());
}

export function useUpdateStatus(): UpdateStatus | null {
  return useSyncExternalStore(subscribe, () => status);
}

// Nur einmal einbinden (Sidebar). Fehler bleiben still, der Hinweis ist reiner Komfort.
export function useLoadUpdateStatus() {
  useEffect(() => {
    api.updateStatus().then(setUpdateStatus).catch(() => {});
  }, []);
}
