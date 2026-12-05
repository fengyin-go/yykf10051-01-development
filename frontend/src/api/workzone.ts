import { request } from './client'

/** 施工区交接看板的接口封装，路径与后端 routers/workzone.py 对齐。 */

export type ActionEnvelope<T = unknown> = {
  ok: boolean
  message: string
  entry?: Record<string, unknown> | null
  data?: T | null
}

export type BoardSegment = { 区间: string; 长度: number }

export type WorkzoneBoard = {
  施工区: {
    id: number
    施工区编号: string
    施工区名称: string
    方向: string
    起点桩号: string
    终点桩号: string
    封闭长度: number
    负责人: string
    看板状态: string
  }
  封闭总长: number
  已放行长度: number
  已领办长度: number
  待领长度: number
  长度守恒: boolean
  放行段: BoardSegment[]
  已领线段: BoardSegment[]
  尚待处置段: BoardSegment[]
  待更正领办: Record<string, unknown>[]
  放行记录: Record<string, unknown>[]
  领办记录: Record<string, unknown>[]
}

export type ClaimResult = {
  领办: {
    id: number
    领办编号: string
    施工区编号: string
    方向: string
    领办起点: string
    领办终点: string
    实领桩号: string
    实领长度: number
    工长: string
    领办状态: string
  }
  派工: Record<string, unknown>
  裁退范围: string
  待领长度: number
  尚待处置段: BoardSegment[]
}

export type ReleaseResult = {
  放行: Record<string, unknown>
  更正领办编号: number[]
  待领长度: number
  尚待处置段: BoardSegment[]
}

export type DispatchList = {
  待派工: Record<string, unknown>[]
  已派工: Record<string, unknown>[]
  待更正: Record<string, unknown>[]
  items: Record<string, unknown>[]
}

async function postEnvelope<T>(path: string, body: unknown): Promise<ActionEnvelope<T>> {
  const response = await request(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return (await response.json()) as ActionEnvelope<T>
}

export async function fetchBoards(): Promise<WorkzoneBoard[]> {
  const response = await request('/api/segment/workzones')
  if (!response.ok) throw new Error('施工区看板读取失败')
  const payload = (await response.json()) as { items: WorkzoneBoard[] }
  return payload.items
}

export function createWorkzone(values: Record<string, string>) {
  return postEnvelope('/api/segment/workzones', { values })
}

export function recordRelease(
  workzoneId: number,
  values: Record<string, string>,
): Promise<ActionEnvelope<ReleaseResult>> {
  return postEnvelope(`/api/segment/workzones/${workzoneId}/releases`, { values })
}

export function registerClaim(
  workzoneId: number,
  values: Record<string, string>,
  autoTrim: boolean,
): Promise<ActionEnvelope<ClaimResult>> {
  return postEnvelope(`/api/segment/workzones/${workzoneId}/claims`, {
    values,
    auto_trim: autoTrim,
  })
}

export async function fetchClaims(): Promise<Record<string, unknown>[]> {
  const response = await request('/api/segment/claims')
  if (!response.ok) throw new Error('领办清单读取失败')
  const payload = (await response.json()) as { items: Record<string, unknown>[] }
  return payload.items
}

export async function fetchDispatch(): Promise<DispatchList> {
  const response = await request('/api/segment/dispatch')
  if (!response.ok) throw new Error('待派工清单读取失败')
  return (await response.json()) as DispatchList
}

export function registerRepair(values: Record<string, string>) {
  return postEnvelope('/api/segment/repairs', { values })
}
