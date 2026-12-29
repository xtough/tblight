// API contract types derived from the FastAPI OpenAPI 3.1 schema
// (generated into ./schema.generated.ts by openapi-typekit).
import type { components, paths } from './schema.generated.ts'

type Schemas = components['schemas']

export interface Page<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

export interface PageParams {
  page?: number
  page_size?: number
}

export type Land = Schemas['Land']
export type LandRegionItem = Schemas['LandRegionItem']
export type LandDetail = Schemas['LandDetail']

export type Region = Schemas['Region']
export type RegionGebietItem = Schemas['RegionGebietItem']
export type RegionDetail = Schemas['RegionDetail']

export type Gebiet = Schemas['Gebiet']
export type ChildGipfelItem = Schemas['ChildGipfelItem']
export type GebietDetail = Schemas['GebietDetail']
export type GruppeDetail = Schemas['GruppeDetail']
export type GruppeLookup = Schemas['GruppeLookup']
export type LandInput = Schemas['LandPayload']
export type RegionInput = Schemas['RegionPayload']
export type GebietInput = Schemas['GebietPayload']
export type GruppeInput = Schemas['GruppePayload']
export type GipfelInput = Schemas['GipfelPayload']
export type WegInput = Schemas['WegPayload']
export type WegMslInput = Schemas['WegMslPayload']
export type BegehungInput = Schemas['BegehungPayload']
export type SeilschaftInput = Schemas['SeilschaftEntry']
export type HierarchyEntity = 'land' | 'region' | 'gebiet' | 'gruppe' | 'gipfel' | 'weg'
export type HierarchySaveRequest = { id?: number } & (
  | { entity: 'land'; payload: LandInput }
  | { entity: 'region'; payload: RegionInput }
  | { entity: 'gebiet'; payload: GebietInput }
  | { entity: 'gruppe'; payload: GruppeInput }
  | { entity: 'gipfel'; payload: GipfelInput }
  | { entity: 'weg'; payload: WegInput }
)
export interface HierarchyDeleteRequest { entity: HierarchyEntity; id: number; force?: boolean }
export interface MslDuplicateDeleteRequest { wegId: number; mslId: number }
export type ReorderResult = Schemas['ReorderResult']
export type ReorderRequest =
  | { entity: 'regionen'; payload: Schemas['RegionReorderPayload'] }
  | { entity: 'gipfel'; payload: Schemas['GipfelReorderPayload'] }
  | { entity: 'begehungen'; payload: Schemas['DayReorderPayload'] }
  | { entity: 'gebiete' | 'wege' | 'seilschaft'; payload: Schemas['ParentReorderPayload'] }
export type EditLookupName =
  | 'gesteine' | 'skalen' | 'q' | 'si' | 'grdsprung' | 'ausrichtung' | 'status'
  | 'wertungheini' | 'wertungkkf' | 'a' | 'c' | 'e' | 'info' | 'lage' | 'n' | 's'
export type EditLookup =
  | Schemas['GesteinLookup'] | Schemas['SkalaLookup'] | Schemas['QualityLookup']
  | Schemas['SiLookup'] | Schemas['GrdsprungLookup'] | Schemas['AusrichtungLookup']
  | Schemas['StatusLookup'] | Schemas['WertungHeiniLookup'] | Schemas['WertungKkfLookup']
  | Schemas['AnforderungLookup'] | Schemas['CharakterLookup'] | Schemas['EignungLookup']
  | Schemas['InfoLookup'] | Schemas['LageLookup'] | Schemas['NeigungLookup'] | Schemas['SicherungLookup']

export type Grade = Schemas['Grade']
export type GradeUiaaLookup = Schemas['GradeUiaaLookup']
export type Person = Schemas['Person']
export type PersonTopArea = Schemas['PersonTopArea']
export type PersonSummary = Schemas['PersonSummary']
export type PersonBegehung = Schemas['PersonBegehung']
export type PersonDetail = Schemas['PersonDetail']
export type PersonInput = Schemas['PersonPayload']
export type OwnerPerson = Schemas['OwnerPerson']
export type Owner = Schemas['OwnerResponse']
export type Nutzer = Schemas['Nutzer']
export type NutzerCreateInput = Schemas['NutzerCreatePayload']

export type GipfelListItem = Schemas['GipfelListItem']
export type GipfelParams = NonNullable<paths['/api/gipfel']['get']['parameters']['query']>
export type GipfelMapParams = NonNullable<paths['/api/gipfel/map']['get']['parameters']['query']>
export type SummitMapStatus = Schemas['SummitMapItem']['STATUS']
export type SummitMapItem = Schemas['SummitMapItem']
export type UnpositionedSummitItem = Schemas['UnpositionedSummitItem']
export type SummitMapResponse = Schemas['SummitMapResponse']
export type GipfelWeg = Schemas['GipfelWeg']
export type GipfelDetail = Schemas['GipfelDetail']

export type WegListItem = Schemas['WegListItem']
export type WegeParams = NonNullable<paths['/api/wege']['get']['parameters']['query']>
export type WegeFilterParams = Omit<WegeParams, 'page' | 'page_size'>

export type WegeTreeParams = NonNullable<paths['/api/wege/tree']['get']['parameters']['query']>
export type WegeTreeLevel = NonNullable<WegeTreeParams['level']>
export type WegeTreeLandItem = Schemas['WegeTreeLandItem']
export type WegeTreeRegionItem = Schemas['WegeTreeRegionItem']
export type WegeTreeGebietItem = Schemas['WegeTreeGebietItem']
export type WegeTreeGruppeItem = Schemas['WegeTreeGruppeItem']
export type WegeTreeGipfelItem = Schemas['WegeTreeGipfelItem']
export type WegeTreeWegItem = Schemas['WegeTreeWegItem']
export type WegeTreeResponse =
  paths['/api/wege/tree']['get']['responses']['200']['content']['application/json']

export type WegBegehung = Schemas['WegBegehung']
export type WegLageTag = Schemas['WegLageTag']
export type WegEignungTag = Schemas['WegEignungTag']
export type WegInfoTag = Schemas['WegInfoTag']
export type WegVariantRef = Schemas['WegVariantRef']
export type WegMslRecord = Schemas['WegMslRecord']
export type WegMslDetail = Schemas['WegMslDetail']
export type MslStatus = WegMslDetail['status']
export type MslSummarySource = Pick<WegListItem, 'TYP' | 'TYP_TEXT' | 'MSL_COUNT' | 'MSL_NSL' | 'MSL_L'>
export type WegDetail = Schemas['WegDetail']

export type OwnerRole = Schemas['BegehungListItem']['OWNER_ROLE']
export type RoleSplitCounts = Pick<
  Schemas['TemporalSummary'],
  'N_TOTAL' | 'N_LEAD' | 'N_FOLLOW' | 'N_ATTEMPTS' | 'N_OTHER'
>

export type BegehungListItem = Schemas['BegehungListItem']
export type BegehungenParams = NonNullable<paths['/api/begehungen']['get']['parameters']['query']>
export type TemporalFilterParams = NonNullable<
  paths['/api/begehungen/zeit/{year}']['get']['parameters']['query']
>

export type BegehungenTreeParams = NonNullable<
  paths['/api/begehungen/tree']['get']['parameters']['query']
>
export type BegehungenTreeLevel = NonNullable<BegehungenTreeParams['level']>
export type BegehungenTreeYearItem = Schemas['BegehungenTreeYearItem']
export type BegehungenTreeMonthItem = Schemas['BegehungenTreeMonthItem']
export type BegehungenTreeDayItem = Schemas['BegehungenTreeDayItem']
export type BegehungenTreeResponse =
  paths['/api/begehungen/tree']['get']['responses']['200']['content']['application/json']

export type TemporalSummary = Schemas['TemporalSummary']
export type YearHeatmapDay = Schemas['YearHeatmapDay']
export type BegehungenYearDetail = Schemas['BegehungenYearDetail']
export type BegehungenMonthDayItem = Schemas['BegehungenMonthDayItem']
export type BegehungenMonthDetail = Schemas['BegehungenMonthDetail']

export type Tagesnotiz = Schemas['Tagesnotiz']
export type TagesnotizCreateInput = Schemas['TagesnotizCreatePayload']
export type TagesnotizUpdateInput = Schemas['TagesnotizUpdatePayload']
export type DeleteResult = Schemas['DeleteResult']

export type BegehungenDayItem = Schemas['BegehungenDayItem']
export type BegehungenDayDetail = Schemas['BegehungenDayDetail']

export type SeilschaftMember = Schemas['SeilschaftMember']
export type BegehungDetail = Schemas['BegehungDetail']

export type StatsSummary = Schemas['StatsSummary']
export type Stats = Schemas['Stats']

export type BackupFormat = NonNullable<
  NonNullable<paths['/api/backup']['get']['parameters']['query']>['format']
>
export type BackupCounts = Schemas['BackupCounts']
export type BackupPreviousInfo = Schemas['BackupPreviousInfo']
export type BackupStatus = Schemas['BackupStatus']
export type BackupRestoreResult = Schemas['BackupRestoreResult']

export type CatalogImportMode = NonNullable<
  NonNullable<paths['/api/catalog/import']['post']['parameters']['query']>['mode']
>
export type CatalogPackageMetadata = Schemas['CatalogPackageMetadata']
export type CatalogEntityDiff = Schemas['CatalogEntityDiff']
export type CatalogEntityCounts = Schemas['CatalogEntityCounts']
export type CatalogNewLookups = Schemas['CatalogNewLookups']
export type CatalogImportPreview = Schemas['CatalogImportPreview']
export type CatalogImportResult = Schemas['CatalogImportResult']
