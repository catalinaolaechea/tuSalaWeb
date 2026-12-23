import { Box, Button, HStack, Text, VStack } from "@chakra-ui/react"
import { Instagram, MessageCircle, Navigation } from "lucide-react"
import type { Sala } from "../types/sala"
import {
  formatearDistancia,
  linkComoLlegar,
  linkInstagram,
  linkWhatsapp,
} from "../utils/formateo"
import ResumenOpiniones from "./resumenOpiniones"

type Props = {
  sala: Sala & { latitud: number; longitud: number }
  distanciaKm?: number // solo en las salas cercanas de otro barrio
  onVerDetalle: () => void
}

export default function TarjetaMapa({ sala, distanciaKm, onVerDetalle }: Props) {
  return (
    <VStack align="stretch" gap={2} minW="220px" css={{ "& p": { margin: 0 } }}>
      <Box>
        {sala.barrio && (
          <Text fontSize="xs" fontWeight="bold" color="blue.600" letterSpacing="wide">
            {sala.barrio.toUpperCase()}
            {distanciaKm !== undefined && ` · ${formatearDistancia(distanciaKm)}`}
          </Text>
        )}
        <Text fontSize="md" fontWeight="bold" lineHeight="short">
          {sala.nombre}
        </Text>
        <Text fontSize="sm" color="gray.600">
          {sala.direccion}
        </Text>
      </Box>

      <ResumenOpiniones resumen={sala.resumen} compacto />

      <HStack gap={2} wrap="wrap">
        <Button size="xs" colorPalette="blue" onClick={onVerDetalle}>
          Ver detalle
        </Button>

        {sala.telefono_whatsapp && (
          <Button size="xs" variant="outline" colorPalette="green" asChild>
            <a href={linkWhatsapp(sala.telefono_whatsapp)} target="_blank" rel="noreferrer">
              <MessageCircle size={14} /> WhatsApp
            </a>
          </Button>
        )}

        {sala.instagram && (
          <Button size="xs" variant="outline" colorPalette="pink" asChild>
            <a href={linkInstagram(sala.instagram)} target="_blank" rel="noreferrer">
              <Instagram size={14} /> Instagram
            </a>
          </Button>
        )}

        <Button size="xs" variant="outline" asChild>
          <a
            href={linkComoLlegar(sala.latitud, sala.longitud)}
            target="_blank"
            rel="noreferrer"
          >
            <Navigation size={14} /> Cómo llegar
          </a>
        </Button>
      </HStack>
    </VStack>
  )
}