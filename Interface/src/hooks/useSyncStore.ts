import { useEffect, useState } from 'react';

/**
 * S'abonne au magasin local (mock API) pour re-rendre l'UI quand les données
 * changent. Sélecteur optionnel pour ne re-rendre que si la valeur dérivée change.
 */
export function useSyncStore<T>(selector: () => T): T {
  const [value, setValue] = useState<T>(selector);
  useEffect(() => {
    const update = () => {
      const next = selector();
      setValue((prev) => (Object.is(prev, next) ? prev : next));
    };
    update();
    return apiSubscribe(update);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return value;
}

import { api } from '@/services/api';
function apiSubscribe(fn: () => void) {
  return api.subscribe(fn);
}
