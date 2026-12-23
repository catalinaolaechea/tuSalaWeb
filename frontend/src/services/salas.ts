import { api } from "./api"
import type {
  CrearSala,
  OpinionNueva,
  PuntoMedioResponse,
  RespuestaAPI,
  SalaParecida,
} from "../types/sala"

export function getSalas(barrio?: string | null) {
  return api.get<RespuestaAPI>("/salas/", {
    params: barrio ? { barrio: barrio.trim() } : {},
  })
}

export function crearSala(data: CrearSala) {
  return api.post("/api/salas/", data)
}

export async function getBarrios(query: string): Promise<string[]> {
  if (!query.trim()) return []

  const res = await api.get<string[]>("/barrios/", {
    params: { q: query }
  })

  return res.data
}

export async function getPuntoMedio(barrios: string[]): Promise<PuntoMedioResponse> {
  const res = await api.post<PuntoMedioResponse>("/punto-medio/", {
    barrios
  })

  return res.data
}

export function opinarSobreSala(salaId: number, opinion: OpinionNueva) {
  return api.post(`/api/salas/${salaId}/valoraciones/`, opinion)
}

export async function buscarSalasPorNombre(nombre: string): Promise<SalaParecida[]> {
  if (nombre.trim().length < 3) return []

  const res = await api.get<SalaParecida[]>("/api/salas/buscar/", {
    params: { q: nombre.trim() },
  })

  return res.data
}