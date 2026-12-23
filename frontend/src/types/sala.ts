export type CrearSala = {
  nombre: string
  direccion: string
  telefono_whatsapp: string | null
  instagram: string | null
  precio: number | null
  calificacion: number | null
}

export type Coordenadas = {
  lat: number
  lng: number
}

// Resumen de las opiniones aprobadas de una sala (lo calcula el backend)
export type ResumenValoraciones = {
  promedio: number | null          // estrellas, con un decimal: 4.3
  cantidad: number                 // cuántas opiniones aprobadas
  precio_mayoritario: number | null // 1 bajo, 2 medio, 3 alto
  pocas_opiniones: boolean         // menos de 3
}

export type Sala = {
  id: number
  nombre: string
  direccion: string
  barrio: string | null

  telefono_whatsapp: string | null
  instagram: string | null

  resumen: ResumenValoraciones

  latitud: number | null
  longitud: number | null
}

export type RespuestaAPI = {
  centro: Coordenadas | null
  salas: Sala[]
}


export type Props = {
  open: boolean
  onClose: () => void
  sala: Sala | null
}

export type Mensaje = {
  texto: string
  autor: string
  tipo: "yo" | "otro"
  color?: string
}

export type StarsProps = {
  calificacion: number 
  onChange?: (value: number) => void
  size?: number
}

export type PuntoMedioResponse = {
  centro: Coordenadas
  barrio: string | null
}

export type OpinionNueva = {
  precio: number | null
  calificacion: number | null
}

export type SalaParecida = {
  id: number
  nombre: string
  direccion: string
  barrio: string | null
}