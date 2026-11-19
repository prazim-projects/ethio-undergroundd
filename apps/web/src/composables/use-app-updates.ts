import { onMounted, onUnmounted, ref } from 'vue';
import { Capacitor } from '@capacitor/core';
import { useRegisterSW } from 'virtual:pwa-register/vue';

/** Discover releases when an installed PWA resumes, without interrupting forms or playback. */
export function useAppUpdates() {
  let registration: ServiceWorkerRegistration | undefined;
  let checking = false;
  let disposed = false;
  let interval: ReturnType<typeof setInterval> | undefined;
  const native = Capacitor.isNativePlatform();
  const state = native
    ? { needRefresh: ref(false), updateServiceWorker: async (_reload?: boolean) => {} }
    : useRegisterSW({
      onRegisteredSW(_url, nextRegistration) {
        if (!disposed) registration = nextRegistration;
      },
    });

  async function checkForUpdate() {
    if (checking || !registration || registration.installing || !navigator.onLine || document.visibilityState !== 'visible') return;
    checking = true;
    try { await registration.update(); }
    catch { /* Keep the current offline shell usable if update discovery fails. */ }
    finally { checking = false; }
  }

  onMounted(() => {
    if (native) return;
    window.addEventListener('focus', checkForUpdate);
    window.addEventListener('online', checkForUpdate);
    document.addEventListener('visibilitychange', checkForUpdate);
    interval = setInterval(checkForUpdate, 60 * 60_000);
  });
  onUnmounted(() => {
    disposed = true;
    clearInterval(interval);
    window.removeEventListener('focus', checkForUpdate);
    window.removeEventListener('online', checkForUpdate);
    document.removeEventListener('visibilitychange', checkForUpdate);
  });
  return state;
}
