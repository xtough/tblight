import { keepPreviousData, queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as api from './endpoints.ts'
import type {
  BegehungenParams,
  BegehungenTreeParams,
  BegehungInput,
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

const STATIC_LOOKUP = { staleTime: 5 * 60_000 }

export const queries = {
  owner: () =>
    queryOptions({ queryKey: ['owner'], queryFn: ({ signal }) => api.fetchOwner(signal), ...STATIC_LOOKUP }),
  laender: () =>
    queryOptions({ queryKey: ['laender'], queryFn: ({ signal }) => api.fetchLaender(signal), ...STATIC_LOOKUP }),
  landDetail: (id: number) =>
    queryOptions({ queryKey: ['laender', 'detail', id], queryFn: ({ signal }) => api.fetchLandDetail(id, signal) }),
  regionen: () =>
    queryOptions({ queryKey: ['regionen'], queryFn: ({ signal }) => api.fetchRegionen(signal), ...STATIC_LOOKUP }),
  regionDetail: (id: number) =>
    queryOptions({ queryKey: ['regionen', 'detail', id], queryFn: ({ signal }) => api.fetchRegionDetail(id, signal) }),
  gebiete: () =>
    queryOptions({ queryKey: ['gebiete'], queryFn: ({ signal }) => api.fetchGebiete(signal), ...STATIC_LOOKUP }),
  gebietDetail: (id: number) =>
    queryOptions({ queryKey: ['gebiete', 'detail', id], queryFn: ({ signal }) => api.fetchGebietDetail(id, signal) }),
  gruppeDetail: (id: number) =>
    queryOptions({ queryKey: ['gipfelgruppen', 'detail', id], queryFn: ({ signal }) => api.fetchGruppeDetail(id, signal) }),
  gruppen: (gebietId?: number) =>
    queryOptions({ queryKey: ['gipfelgruppen', 'list', gebietId], queryFn: ({ signal }) => api.fetchGruppen(gebietId, signal), ...STATIC_LOOKUP }),
  editLookup: (name: EditLookupName) =>
    queryOptions({ queryKey: ['edit-lookups', name], queryFn: ({ signal }) => api.fetchEditLookup(name, signal), ...STATIC_LOOKUP }),
  grades: () =>
    queryOptions({ queryKey: ['grades'], queryFn: ({ signal }) => api.fetchGrades(signal), ...STATIC_LOOKUP }),
  gradeUiaa: () =>
    queryOptions({ queryKey: ['gradeuiaa'], queryFn: ({ signal }) => api.fetchGradeUiaa(signal), ...STATIC_LOOKUP }),
  gipfeltypen: () =>
    queryOptions({ queryKey: ['gipfeltypen'], queryFn: ({ signal }) => api.fetchGipfeltypen(signal), ...STATIC_LOOKUP }),
  wegetypen: () =>
    queryOptions({ queryKey: ['wegetypen'], queryFn: ({ signal }) => api.fetchWegetypen(signal), ...STATIC_LOOKUP }),
  begart: () => queryOptions({ queryKey: ['begart'], queryFn: ({ signal }) => api.fetchBegart(signal), ...STATIC_LOOKUP }),
  begstil: () => queryOptions({ queryKey: ['begstil'], queryFn: ({ signal }) => api.fetchBegstil(signal), ...STATIC_LOOKUP }),
  personen: () =>
    queryOptions({ queryKey: ['personen'], queryFn: ({ signal }) => api.fetchPersonen(signal), ...STATIC_LOOKUP }),
  personDetail: (id: number) =>
    queryOptions({
      queryKey: ['personen', 'detail', id],
      queryFn: ({ signal }) => api.fetchPersonDetail(id, signal),
    }),
  gipfel: (params: GipfelParams) =>
    queryOptions({ queryKey: ['gipfel', params], queryFn: ({ signal }) => api.fetchGipfel(params, signal) }),
  gipfelMap: (params: GipfelMapParams) =>
    queryOptions({
      queryKey: ['gipfel', 'map', params],
      queryFn: ({ signal }) => api.fetchGipfelMap(params, signal),
      placeholderData: keepPreviousData,
    }),
  gipfelDetail: (id: number) =>
    queryOptions({ queryKey: ['gipfel', 'detail', id], queryFn: ({ signal }) => api.fetchGipfelDetail(id, signal) }),
  wege: (params: WegeParams) =>
    queryOptions({
      queryKey: ['wege', params],
      queryFn: ({ signal }) => api.fetchWege(params, signal),
      placeholderData: keepPreviousData,
    }),
  wegeTree: (params: WegeTreeParams) =>
    queryOptions({
      queryKey: ['wege', 'tree', params],
      queryFn: ({ signal }) => api.fetchWegeTree(params, signal),
    }),
  wegDetail: (id: number) =>
    queryOptions({ queryKey: ['wege', 'detail', id], queryFn: ({ signal }) => api.fetchWegDetail(id, signal) }),
  begehungen: (params: BegehungenParams) =>
    queryOptions({
      queryKey: ['begehungen', params],
      queryFn: ({ signal }) => api.fetchBegehungen(params, signal),
      placeholderData: keepPreviousData,
    }),
  begehungenTree: (params: BegehungenTreeParams) =>
    queryOptions({
      queryKey: ['begehungen', 'tree', params],
      queryFn: ({ signal }) => api.fetchBegehungenTree(params, signal),
    }),
  begehungenYear: (year: number, params?: TemporalFilterParams) =>
    queryOptions({
      queryKey: ['begehungen', 'zeit', 'year', year, params ?? {}],
      queryFn: ({ signal }) => api.fetchBegehungenYear(year, params, signal),
    }),
  begehungenMonth: (year: number, month: number, params?: TemporalFilterParams) =>
    queryOptions({
      queryKey: ['begehungen', 'zeit', 'month', year, month, params ?? {}],
      queryFn: ({ signal }) => api.fetchBegehungenMonth(year, month, params, signal),
    }),
  begehungenDay: (year: number, month: number, day: number, params?: TemporalFilterParams) =>
    queryOptions({
      queryKey: ['begehungen', 'zeit', 'day', year, month, day, params ?? {}],
      queryFn: ({ signal }) => api.fetchBegehungenDay(year, month, day, params, signal),
    }),
  begehungDetail: (id: number) =>
    queryOptions({
      queryKey: ['begehungen', 'detail', id],
      queryFn: ({ signal }) => api.fetchBegehungDetail(id, signal),
    }),
  stats: () => queryOptions({ queryKey: ['stats'], queryFn: ({ signal }) => api.fetchStats(signal) }),
  backupStatus: () =>
    queryOptions({ queryKey: ['backup', 'status'], queryFn: ({ signal }) => api.fetchBackupStatus(signal) }),
}

export const useOwner = () => useQuery(queries.owner())
export const useLaender = () => useQuery(queries.laender())
export const useLandDetail = (id: number) => useQuery(queries.landDetail(id))
export const useRegionen = () => useQuery(queries.regionen())
export const useRegionDetail = (id: number) => useQuery(queries.regionDetail(id))
export const useGebiete = () => useQuery(queries.gebiete())
export const useGebietDetail = (id: number) => useQuery(queries.gebietDetail(id))
export const useGruppeDetail = (id: number) => useQuery(queries.gruppeDetail(id))
export const useGruppen = (gebietId?: number) => useQuery(queries.gruppen(gebietId))
export const useEditLookup = (name: EditLookupName) => useQuery(queries.editLookup(name))
export const useGrades = () => useQuery(queries.grades())
export const useGradeUiaa = () => useQuery(queries.gradeUiaa())
export const usePersonen = () => useQuery(queries.personen())
export const usePersonDetail = (id: number) => useQuery(queries.personDetail(id))
export const useGipfel = (params: GipfelParams) => useQuery(queries.gipfel(params))
export const useGipfelMap = (params: GipfelMapParams, enabled = true) =>
  useQuery({ ...queries.gipfelMap(params), enabled })
export const useGipfelDetail = (id: number) => useQuery(queries.gipfelDetail(id))
export const useWege = (params: WegeParams) => useQuery(queries.wege(params))
export const useWegDetail = (id: number) => useQuery(queries.wegDetail(id))
export const useBegehungen = (params: BegehungenParams) => useQuery(queries.begehungen(params))
export const useBegehungenYear = (year: number, params?: TemporalFilterParams) =>
  useQuery(queries.begehungenYear(year, params))
export const useBegehungenMonth = (year: number, month: number, params?: TemporalFilterParams) =>
  useQuery(queries.begehungenMonth(year, month, params))
export const useBegehungenDay = (year: number, month: number, day: number, params?: TemporalFilterParams) =>
  useQuery(queries.begehungenDay(year, month, day, params))
export const useBegehungDetail = (id: number) => useQuery(queries.begehungDetail(id))
export const useStats = () => useQuery(queries.stats())
export const useBackupStatus = () => useQuery(queries.backupStatus())

function invalidateLogbook(qc: ReturnType<typeof useQueryClient>) {
  for (const key of ['laender', 'regionen', 'gebiete', 'gipfelgruppen', 'gipfel', 'wege', 'begehungen', 'personen', 'owner', 'stats', 'backup']) {
    void qc.invalidateQueries({ queryKey: [key] })
  }
}

export function useSaveHierarchy() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: (request: HierarchySaveRequest) => api.saveHierarchy(request), onSuccess: () => invalidateLogbook(qc) })
}

export function useDeleteHierarchy() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: (request: HierarchyDeleteRequest) => api.deleteHierarchy(request), onSuccess: () => invalidateLogbook(qc) })
}

export function useDeleteWegMslDuplicate() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (request: MslDuplicateDeleteRequest) => api.deleteWegMslDuplicate(request),
    onSuccess: () => invalidateLogbook(qc),
  })
}

export function useCreateBegehung() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: (payload: BegehungInput) => api.createBegehung(payload), onSuccess: () => invalidateLogbook(qc) })
}

export function useUpdateBegehung() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: ({ id, payload }: { id: number; payload: BegehungInput }) => api.updateBegehung(id, payload), onSuccess: () => invalidateLogbook(qc) })
}

export function useDeleteBegehung() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: ({ id, force = false }: { id: number; force?: boolean }) => api.deleteBegehung(id, force), onSuccess: () => invalidateLogbook(qc) })
}

export function useReorderEntity() {
  const qc = useQueryClient()
  return useMutation({ mutationFn: (request: ReorderRequest) => api.reorderEntity(request), onSuccess: () => invalidateLogbook(qc) })
}

export function useCreateTagesnotiz() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: TagesnotizCreateInput) => api.createTagesnotiz(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['begehungen', 'zeit'] })
      void qc.invalidateQueries({ queryKey: ['begehungen', 'tree'] })
    },
  })
}

export function useUpdateTagesnotiz() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: TagesnotizUpdateInput }) => api.updateTagesnotiz(id, payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['begehungen', 'zeit'] })
      void qc.invalidateQueries({ queryKey: ['begehungen', 'tree'] })
    },
  })
}

export function useDeleteTagesnotiz() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.deleteTagesnotiz(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['begehungen', 'zeit'] })
      void qc.invalidateQueries({ queryKey: ['begehungen', 'tree'] })
    },
  })
}

function invalidatePersonRelated(qc: ReturnType<typeof useQueryClient>) {
  void qc.invalidateQueries({ queryKey: ['personen'] })
  void qc.invalidateQueries({ queryKey: ['owner'] })
  void qc.invalidateQueries({ queryKey: ['begehungen'] })
  void qc.invalidateQueries({ queryKey: ['stats'] })
}

export function useCreatePerson() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: PersonInput) => api.createPerson(payload),
    onSuccess: () => invalidatePersonRelated(qc),
  })
}

export function useUpdatePerson() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: PersonInput }) => api.updatePerson(id, payload),
    onSuccess: () => invalidatePersonRelated(qc),
  })
}

export function useDeletePerson() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, force = false }: { id: number; force?: boolean }) => api.deletePerson(id, force),
    onSuccess: () => invalidatePersonRelated(qc),
  })
}

export function useCreateNutzer() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: NutzerCreateInput) => api.createNutzer(payload),
    onSuccess: () => invalidateLogbook(qc),
  })
}
