import { useEffect, useState } from 'react';
import { useApi } from '../../api/ApiProvider';
import type { ThreadSheet } from '../../contracts/threads';
import { es } from '../../copy/es';
import { Card } from '../../shared/components/Card';

/** Qué hilo cargar en cada cambio, leído del JEF escrito. Si la lista no llega, no se muestra nada: no bloquea la descarga. */
export function ThreadsPanel({ jobId }: { jobId: string }) {
  const api = useApi();
  const [sheet, setSheet] = useState<ThreadSheet>();
  useEffect(() => {
    let current = true;
    api.getThreads(jobId).then((value) => current && setSheet(value)).catch(() => undefined);
    return () => {
      current = false;
    };
  }, [api, jobId]);
  if (!sheet || sheet.threads.length === 0) return null;
  const text = es.threads;
  return (
    <Card>
      <Card.Header>{text.title}</Card.Header>
      <Card.Body>
        <p className="field__hint">{text.intro}</p>
        <ol className="threads">
          {sheet.threads.map((thread) => (
            <li key={thread.block} className="threads__item">
              <span className="threads__swatch" style={{ background: thread.hex }} aria-hidden="true" />
              <span>
                <strong>{text.line(thread.janome_number, thread.name)}</strong>
                <span className="field__hint"> · {text.stitches(thread.stitches)}</span>
                {thread.tiny && <span className="field__hint"> · {text.tiny}</span>}
              </span>
            </li>
          ))}
        </ol>
      </Card.Body>
    </Card>
  );
}
