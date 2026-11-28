// CAMBIO PROPUESTO (fuera de OpenAPI v0.1): GET /jobs/{id}/threads. Forma de services/api/embroidery_api/threads.py.
// Los hilos de la carta Janome que pide el JEF escrito, bloque por bloque, en el orden en que se cosen.

export interface JobThread {
  block: number;
  janome_number: string | null;
  name: string | null;
  hex: string;
  stitches: number;
  /** Bloque con tan pocas puntadas que casi no se ve, pero igual obliga a cambiar el hilo. */
  tiny: boolean;
}

export interface ThreadSheet {
  schema_version: string;
  job_id: string;
  chart: string;
  threads: JobThread[];
  tiny_below_stitches: number;
}
