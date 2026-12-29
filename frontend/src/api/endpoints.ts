import { apiClient, cleanQuery, getBlob, postBinaryJson, unwrap } from './client.ts'
import type {
  BackupFormat,
  BackupRestoreResult,
  BegehungenParams,
  BegehungenTreeParams,
  BegehungInput,
  CatalogImportMode,
  CatalogImportPreview,
  CatalogImportResult,
  EditLookup,
  EditLookupName,
  GipfelMapParams,
  GipfelParams,
  HierarchyDeleteRequest,
  HierarchySaveRequest,
  MslDuplicateDeleteRequest,
  NutzerCreateInput,
  PersonInput,
  ReorderRequest,
  TagesnotizCreateInput,
  TagesnotizUpdateInput,
  TemporalFilterParams,
  WegeParams,
  WegeTreeParams,
} from './types.ts'

type Signal = AbortSignal | undefined

export const fetchLaender = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/laender', { signal }))

export const fetchLandDetail = async (id: number, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/laender/{land_id}', { params: { path: { land_id: id } }, signal }))

export const fetchRegionen = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/regionen', { signal }))

export const fetchRegionDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/regionen/{region_id}', { params: { path: { region_id: id } }, signal }),
  )

export const fetchGebiete = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gebiete', { signal }))

export const fetchGebietDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/gebiete/{gebiet_id}', { params: { path: { gebiet_id: id } }, signal }),
  )

export const fetchGruppeDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/gipfelgruppen/{gruppe_id}', {
      params: { path: { gruppe_id: id } },
      signal,
    }),
  )

export const fetchGruppen = async (gebietId?: number, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gipfelgruppen', {
    params: { query: gebietId === undefined ? {} : { gebiet_id: gebietId } }, signal,
  }))

export const fetchEditLookup = async (name: EditLookupName, signal?: Signal): Promise<EditLookup[]> =>
  unwrap(await apiClient.GET(`/api/${name}`, { signal }))

export async function saveHierarchy(request: HierarchySaveRequest, signal?: Signal) {
  const { id } = request
  switch (request.entity) {
    case 'land': return id === undefined
      ? unwrap(await apiClient.POST('/api/laender', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/laender/{land_id}', { params: { path: { land_id: id } }, body: request.payload, signal }))
    case 'region': return id === undefined
      ? unwrap(await apiClient.POST('/api/regionen', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/regionen/{region_id}', { params: { path: { region_id: id } }, body: request.payload, signal }))
    case 'gebiet': return id === undefined
      ? unwrap(await apiClient.POST('/api/gebiete', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/gebiete/{gebiet_id}', { params: { path: { gebiet_id: id } }, body: request.payload, signal }))
    case 'gruppe': return id === undefined
      ? unwrap(await apiClient.POST('/api/gipfelgruppen', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/gipfelgruppen/{gruppe_id}', { params: { path: { gruppe_id: id } }, body: request.payload, signal }))
    case 'gipfel': return id === undefined
      ? unwrap(await apiClient.POST('/api/gipfel', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/gipfel/{gipfel_id}', { params: { path: { gipfel_id: id } }, body: request.payload, signal }))
    case 'weg': return id === undefined
      ? unwrap(await apiClient.POST('/api/wege', { body: request.payload, signal }))
      : unwrap(await apiClient.PUT('/api/wege/{weg_id}', { params: { path: { weg_id: id } }, body: request.payload, signal }))
  }
}

export async function deleteHierarchy({ entity, id, force = false }: HierarchyDeleteRequest, signal?: Signal) {
  const query = force ? { force: true } : undefined
  switch (entity) {
    case 'land': return unwrap(await apiClient.DELETE('/api/laender/{land_id}', { params: { path: { land_id: id }, query }, signal }))
    case 'region': return unwrap(await apiClient.DELETE('/api/regionen/{region_id}', { params: { path: { region_id: id }, query }, signal }))
    case 'gebiet': return unwrap(await apiClient.DELETE('/api/gebiete/{gebiet_id}', { params: { path: { gebiet_id: id }, query }, signal }))
    case 'gruppe': return unwrap(await apiClient.DELETE('/api/gipfelgruppen/{gruppe_id}', { params: { path: { gruppe_id: id }, query }, signal }))
    case 'gipfel': return unwrap(await apiClient.DELETE('/api/gipfel/{gipfel_id}', { params: { path: { gipfel_id: id }, query }, signal }))
    case 'weg': return unwrap(await apiClient.DELETE('/api/wege/{weg_id}', { params: { path: { weg_id: id }, query }, signal }))
  }
}

export const createBegehung = async (payload: BegehungInput, signal?: Signal) =>
  unwrap(await apiClient.POST('/api/begehungen', { body: payload, signal }))

export const updateBegehung = async (id: number, payload: BegehungInput, signal?: Signal) =>
  unwrap(await apiClient.PUT('/api/begehungen/{beg_id}', { params: { path: { beg_id: id } }, body: payload, signal }))

export const deleteBegehung = async (id: number, force = false, signal?: Signal) =>
  unwrap(await apiClient.DELETE('/api/begehungen/{beg_id}', { params: { path: { beg_id: id }, query: force ? { force: true } : undefined }, signal }))

export async function reorderEntity(request: ReorderRequest, signal?: Signal) {
  switch (request.entity) {
    case 'regionen': return unwrap(await apiClient.POST('/api/regionen/reorder', { body: request.payload, signal }))
    case 'gipfel': return unwrap(await apiClient.POST('/api/gipfel/reorder', { body: request.payload, signal }))
    case 'begehungen': return unwrap(await apiClient.POST('/api/begehungen/reorder', { body: request.payload, signal }))
    default: return unwrap(await apiClient.POST(`/api/${request.entity}/reorder`, { body: request.payload, signal }))
  }
}

export const fetchGrades = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/grade_lookup', { signal }))

export const fetchGradeUiaa = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gradeuiaa', { signal }))

export const deleteWegMslDuplicate = async (
  { wegId, mslId }: MslDuplicateDeleteRequest,
  signal?: Signal,
) =>
  unwrap(
    await apiClient.DELETE('/api/wege/{weg_id}/msl/{msl_id}', {
      params: { path: { weg_id: wegId, msl_id: mslId } },
      signal,
    }),
  )

export const fetchGipfeltypen = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gipfeltypen', { signal }))

export const fetchWegetypen = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/wegetypen', { signal }))

export const fetchBegart = async (signal?: Signal) => unwrap(await apiClient.GET('/api/begart', { signal }))
export const fetchBegstil = async (signal?: Signal) => unwrap(await apiClient.GET('/api/begstil', { signal }))

export const fetchPersonen = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/personen', { signal }))

export const fetchPersonDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/personen/{person_id}', {
      params: { path: { person_id: id } },
      signal,
    }),
  )

export const createPerson = async (payload: PersonInput, signal?: Signal) =>
  unwrap(await apiClient.POST('/api/personen', { body: payload, signal }))

export const updatePerson = async (id: number, payload: PersonInput, signal?: Signal) =>
  unwrap(
    await apiClient.PUT('/api/personen/{person_id}', {
      params: { path: { person_id: id } },
      body: payload,
      signal,
    }),
  )

export const deletePerson = async (id: number, force = false, signal?: Signal) =>
  unwrap(
    await apiClient.DELETE('/api/personen/{person_id}', {
      params: { path: { person_id: id }, query: force ? { force: true } : undefined },
      signal,
    }),
  )

export const fetchOwner = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/owner', { signal }))

export const createNutzer = async (payload: NutzerCreateInput, signal?: Signal) =>
  unwrap(await apiClient.POST('/api/nutzer', { body: payload, signal }))

export const fetchGipfel = async (params: GipfelParams, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gipfel', { params: { query: cleanQuery(params) }, signal }))

export const fetchGipfelMap = async (params: GipfelMapParams, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/gipfel/map', { params: { query: cleanQuery(params) }, signal }))

export const fetchGipfelDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/gipfel/{gipfel_id}', { params: { path: { gipfel_id: id } }, signal }),
  )

export const fetchWege = async (params: WegeParams, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/wege', { params: { query: cleanQuery(params) }, signal }))

export const fetchWegeTree = async (params: WegeTreeParams, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/wege/tree', { params: { query: cleanQuery(params) }, signal }))

export const fetchWegDetail = async (id: number, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/wege/{weg_id}', { params: { path: { weg_id: id } }, signal }))

export const fetchBegehungen = async (params: BegehungenParams, signal?: Signal) =>
  unwrap(await apiClient.GET('/api/begehungen', { params: { query: cleanQuery(params) }, signal }))

export const fetchBegehungenTree = async (params: BegehungenTreeParams, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/begehungen/tree', { params: { query: cleanQuery(params) }, signal }),
  )

export const fetchBegehungenYear = async (
  year: number,
  params?: TemporalFilterParams,
  signal?: Signal,
) =>
  unwrap(
    await apiClient.GET('/api/begehungen/zeit/{year}', {
      params: { path: { year }, query: cleanQuery(params) },
      signal,
    }),
  )

export const fetchBegehungenMonth = async (
  year: number,
  month: number,
  params?: TemporalFilterParams,
  signal?: Signal,
) =>
  unwrap(
    await apiClient.GET('/api/begehungen/zeit/{year}/{month}', {
      params: { path: { year, month }, query: cleanQuery(params) },
      signal,
    }),
  )

export const fetchBegehungenDay = async (
  year: number,
  month: number,
  day: number,
  params?: TemporalFilterParams,
  signal?: Signal,
) =>
  unwrap(
    await apiClient.GET('/api/begehungen/zeit/{year}/{month}/{day}', {
      params: { path: { year, month, day }, query: cleanQuery(params) },
      signal,
    }),
  )

export const fetchBegehungDetail = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.GET('/api/begehungen/{beg_id}', { params: { path: { beg_id: id } }, signal }),
  )

export const createTagesnotiz = async (payload: TagesnotizCreateInput, signal?: Signal) =>
  unwrap(await apiClient.POST('/api/tagesnotizen', { body: payload, signal }))

export const updateTagesnotiz = async (
  id: number,
  payload: TagesnotizUpdateInput,
  signal?: Signal,
) =>
  unwrap(
    await apiClient.PUT('/api/tagesnotizen/{notiz_id}', {
      params: { path: { notiz_id: id } },
      body: payload,
      signal,
    }),
  )

export const deleteTagesnotiz = async (id: number, signal?: Signal) =>
  unwrap(
    await apiClient.DELETE('/api/tagesnotizen/{notiz_id}', {
      params: { path: { notiz_id: id } },
      signal,
    }),
  )

export const fetchStats = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/stats', { signal }))

export const fetchBackupStatus = async (signal?: Signal) =>
  unwrap(await apiClient.GET('/api/backup/status', { signal }))

export const downloadBackup = (format: BackupFormat, signal?: Signal) =>
  getBlob('/backup', { format }, signal)

export const restoreBackup = (file: Blob, signal?: Signal) =>
  postBinaryJson<BackupRestoreResult>(
    '/backup/restore',
    file,
    file.type || 'application/octet-stream',
    signal,
  )

export const previewCatalogImport = (
  file: Blob,
  mode: CatalogImportMode = 'fill-missing',
  signal?: Signal,
) =>
  postBinaryJson<CatalogImportPreview>(
    '/catalog/import/preview',
    file,
    file.type || 'application/octet-stream',
    signal,
    { mode },
  )

export const applyCatalogImport = (
  file: Blob,
  mode: CatalogImportMode = 'fill-missing',
  signal?: Signal,
) =>
  postBinaryJson<CatalogImportResult>(
    '/catalog/import',
    file,
    file.type || 'application/octet-stream',
    signal,
    { mode },
  )
