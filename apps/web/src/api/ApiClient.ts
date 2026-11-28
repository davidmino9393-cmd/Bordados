import type { AnalysisDecision, AnalysisSpec } from '../contracts/analysis';
import type { ThreadSheet } from '../contracts/threads';
import type { AuthorizedArtifactManifest } from '../contracts/artifacts';
import type { JobCreate, JobResponse } from '../contracts/job';
import type { ConfirmedInscription, InscriptionReport, InscriptionSizeQuery } from '../contracts/inscriptions';
import type { LegibilityCheck, LegibilityQuery } from '../contracts/legibility';
import type {
  AssetPurpose,
  DerivedRevisionRequest,
  InitialRevisionRequest,
  ProjectDetail,
  ProjectList,
  ProjectResponse,
  RevisionResponse,
  SourceAsset,
} from '../contracts/project';
import type { SewoutRecordRequest, SewoutResponse } from '../contracts/sewout';
import type { ProfileCatalog } from '../contracts/settings';

export interface ProjectCursors {
  assetsCursor?: string;
  jobsCursor?: string;
}

/** Códigos propios del cliente, además de los ErrorCode del contrato. */
export const ClientErrorCode = {
  Network: 'NETWORK',
  Timeout: 'TIMEOUT',
  NotImplemented: 'NOT_IMPLEMENTED',
  Unexpected: 'UNEXPECTED',
} as const;

export class ApiError extends Error {
  constructor(
    /** ErrorCode del contrato o ClientErrorCode. */
    public readonly code: string,
    message: string,
    public readonly status?: number,
    public readonly requestId?: string,
    /** Texto del servidor, cuando explica el motivo mejor que el mensaje por código. */
    public readonly detail?: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const TRANSIENT_CODES: readonly string[] = [
  ClientErrorCode.Network,
  ClientErrorCode.Timeout,
  'SERVICE_UNAVAILABLE',
  'INTERNAL_ERROR',
  'RATE_LIMITED',
];

/** Errores que pueden resolverse solos: tiene sentido reintentar la consulta. */
export function isTransientError(error: unknown): boolean {
  return error instanceof ApiError && TRANSIENT_CODES.includes(error.code);
}

/**
 * Superficie que la web consume (openapi.json). Todos los POST aceptan una clave
 * de idempotencia; si se omite, el cliente genera una. Reutilizar la clave al
 * reintentar el mismo envío evita duplicar proyectos, revisiones y trabajos.
 */
export interface ApiClient {
  /** true cuando las respuestas son simuladas. La UI lo muestra siempre. */
  readonly isSimulated: boolean;
  getProfiles(): Promise<ProfileCatalog>;
  /** Primera página, o la siguiente si se pasa el `next_cursor` de la anterior. */
  listProjects(cursor?: string): Promise<ProjectList>;
  createProject(name: string, idempotencyKey?: string): Promise<ProjectResponse>;
  /** Un cursor pagina los archivos y otro los trabajos; sin cursores, la primera página de ambos. */
  getProject(projectId: string, cursors?: ProjectCursors): Promise<ProjectDetail>;
  /** `purpose` por defecto `design`; las fotos de una muestra física se suben como `sewout_photo`. */
  uploadAsset(projectId: string, file: File, idempotencyKey?: string, purpose?: AssetPurpose): Promise<SourceAsset>;
  /** Paso 3 del flujo inicial: `base_revision_id: null`. */
  createInitialRevision(
    projectId: string,
    request: InitialRevisionRequest,
    idempotencyKey?: string,
  ): Promise<RevisionResponse>;
  /** Paso 4: exige el `revision_id` creado antes; no hay revisión implícita. */
  createJob(projectId: string, request: JobCreate, idempotencyKey?: string): Promise<JobResponse>;
  getJob(jobId: string): Promise<JobResponse>;
  /** Siempre emite URLs nuevas (vencen en 300 s). */
  getArtifacts(jobId: string): Promise<AuthorizedArtifactManifest>;
  /** CAMBIO PROPUESTO (fuera de OpenAPI v0.1): hilos Janome del JEF escrito. */
  getThreads(jobId: string): Promise<ThreadSheet>;
  /** 202: solo registra la solicitud; el estado `cancelled` lo publica el servidor. */
  cancelJob(jobId: string, idempotencyKey?: string): Promise<JobResponse>;
  /**
   * CAMBIO PROPUESTO (H2, no existe en OpenAPI v0.1): análisis visual de un trabajo de imagen.
   * Hasta que el backend lo ofrezca, solo lo responde el cliente simulado.
   */
  getAnalysis(jobId: string): Promise<AnalysisSpec>;
  /**
   * CAMBIO PROPUESTO (H2): aprobar el análisis (con regiones marcadas) o cambiar de proveedor.
   * Devuelve el trabajo nuevo; el que estaba en needs_review no se modifica.
   */
  decideAnalysis(jobId: string, decision: AnalysisDecision, idempotencyKey?: string): Promise<JobResponse>;
  /**
   * CAMBIO PROPUESTO (orden 3.2, no existe en OpenAPI v0.1): mide el ancho de trazo de una imagen al tamaño pedido y
   * devuelve el aviso de legibilidad con números. No crea nada ni bloquea: es una consulta.
   */
  getLegibility(projectId: string, assetId: string, query: LegibilityQuery): Promise<LegibilityCheck>;
  /** CAMBIO PROPUESTO (guía 1.3): inscripciones detectadas en la imagen, con la altura de letra al tamaño pedido. */
  getInscriptions(projectId: string, assetId: string, size: InscriptionSizeQuery): Promise<InscriptionReport>;
  /** Guarda la frase exacta de cada inscripción (reemplaza las confirmaciones anteriores). */
  confirmInscriptions(
    projectId: string,
    assetId: string,
    confirmed: ConfirmedInscription[],
    size: InscriptionSizeQuery,
  ): Promise<InscriptionReport>;
  /** Registra la muestra física de una revisión; nunca cambia el estado digital del trabajo. */
  recordSewout(projectId: string, request: SewoutRecordRequest, idempotencyKey?: string): Promise<SewoutResponse>;
  /** Variante de tamaño o corrección: responde con el trabajo nuevo. */
  createDerivedRevision(
    projectId: string,
    request: DerivedRevisionRequest,
    idempotencyKey?: string,
  ): Promise<JobResponse>;
}
