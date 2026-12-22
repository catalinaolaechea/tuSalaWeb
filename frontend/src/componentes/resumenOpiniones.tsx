import { HStack, Text, VStack, Badge } from "@chakra-ui/react"
import type { ResumenValoraciones } from "../types/sala"
import { Stars } from "../utils/starsRender"

const NOMBRE_PRECIO: Record<number, string> = {
  1: "precio bajo",
  2: "precio medio",
  3: "precio alto",
}

// 4.5 -> "4,5"
function formatearPromedio(promedio: number) {
  return promedio.toLocaleString("es-AR", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })
}

function textoOpiniones(cantidad: number) {
  return cantidad === 1 ? "1 opinión" : `${cantidad} opiniones`
}

type Props = {
  resumen: ResumenValoraciones
  compacto?: boolean // en la tarjeta de la lista: una sola línea
}

export default function ResumenOpiniones({ resumen, compacto = false }: Props) {
  const { promedio, cantidad, precio_mayoritario, pocas_opiniones } = resumen

  if (cantidad === 0) {
    return (
      <Text color="gray.500" fontSize="sm">
        Sin opiniones todavía
      </Text>
    )
  }

  const precio = precio_mayoritario ? "$".repeat(precio_mayoritario) : null

  if (compacto) {
    return (
      <HStack gap={2} fontSize="sm" color="gray.700" wrap="wrap">
        {promedio !== null && (
          <Text fontWeight="semibold">★ {formatearPromedio(promedio)}</Text>
        )}
        <Text color="gray.500">· {textoOpiniones(cantidad)}</Text>
        {precio && <Text color="gray.500">· {precio}</Text>}
        {pocas_opiniones && (
          <Badge colorPalette="yellow" variant="subtle">
            Pocas opiniones todavía
          </Badge>
        )}
      </HStack>
    )
  }

  return (
    <VStack align="start" gap={2} w="100%">
      {promedio !== null && (
        <HStack gap={2}>
          {/* Redondeado a medio punto: 4,3 -> 4,5 estrellas */}
          <Stars calificacion={Math.round(promedio * 2) / 2} />
          <Text fontWeight="bold">{formatearPromedio(promedio)}</Text>
          <Text color="gray.500">de 5</Text>
        </HStack>
      )}

      {precio && precio_mayoritario && (
        <Text>
          La mayoría dice: <b>{precio}</b> ({NOMBRE_PRECIO[precio_mayoritario]})
        </Text>
      )}

      <Text color="gray.500" fontSize="sm">
        Promedio de {textoOpiniones(cantidad)} de músicos
        {pocas_opiniones && " · Pocas opiniones todavía"}
      </Text>
    </VStack>
  )
}