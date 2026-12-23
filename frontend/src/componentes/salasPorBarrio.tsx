import { Link as RouterLink, useSearchParams } from "react-router-dom"
import { CircleMarker, MapContainer, TileLayer, Marker, Popup, Tooltip, useMap } from "react-leaflet"
import { 
  Box, 
  Heading, 
  Link,
  Text, 
  VStack,
  useDisclosure
} from "@chakra-ui/react"
import "leaflet/dist/leaflet.css"
import { useEffect, useState } from "react"

import DetalleDeLaSala from "./detalleDeSala"
import ResumenOpiniones from "./resumenOpiniones"
import type { Sala } from "../types/sala"
import { formatearBarrio } from "../utils/formateo"
import { useSalas } from "../hooks/useSalas"

// 1.7 -> "a 1,7 km" · 0.4 -> "a 400 m"
function formatearDistancia(km: number) {
  if (km < 1) return `a ${Math.round(km * 10) * 100} m`
  return `a ${km.toLocaleString("es-AR", { maximumFractionDigits: 1 })} km`
}

type TarjetaSalaProps = {
  sala: Sala
  distanciaKm?: number // solo en las salas cercanas de otro barrio
  onClick: () => void
}

function TarjetaSala({ sala, distanciaKm, onClick }: TarjetaSalaProps) {
  return (
    <Box
      p={5}
      bg="white"
      borderRadius="md"
      boxShadow="sm"
      cursor="pointer"
      _hover={{ boxShadow: "md", transform: "scale(1.01)" }}
      onClick={onClick}
    >
      <Heading size="md">{sala.nombre}</Heading>

      <Text color="gray.600">
        {sala.direccion}, {sala.barrio}
      </Text>

      {distanciaKm !== undefined && (
        <Text color="blue.600" fontSize="sm" fontWeight="medium" mt={1}>
          {formatearDistancia(distanciaKm)} · {sala.barrio}
        </Text>
      )}

      <Box mt={2}>
        <ResumenOpiniones resumen={sala.resumen} compacto />
      </Box>
    </Box>
  )
}

function RecentrarMapa({ centro }: { centro: [number, number] }) {
  const map = useMap()

  useEffect(() => {
    map.setView(centro, map.getZoom())
  }, [map, centro])

  return null
}

export default function SalasPorBarrio() {
  const { open , onOpen, onClose } = useDisclosure()
  const [salaSeleccionada, setSalaSeleccionada] = useState<Sala | null>(null)

  const [searchParams] = useSearchParams()
  const barrio = searchParams.get("barrio")

  const { salas, cercanas, centro, loading } = useSalas(barrio)

  function tieneCoords(sala: Sala): sala is Sala & {
    latitud: number
    longitud: number
  } {
    return (
      typeof sala.latitud === "number" &&
      typeof sala.longitud === "number"
    )
  }
  // En el mapa van las del barrio y, si no hay, las cercanas
  const salasConCoords = [...salas, ...cercanas].filter(tieneCoords)

  const abrirDetalle = (sala: Sala) => {
    setSalaSeleccionada(sala)
    onOpen()
  }

  return (
    <Box maxW="1100px" mx="auto" mt={10} px={6}>

      {/* TITLE */}
      <Heading mb={6}>
        {barrio 
          ? `Salas en ${formatearBarrio(barrio)}`
          : "Salas de ensayo en CABA"}
      </Heading>

      {/* LOADING */}
      {loading && <Text>Cargando salas...</Text>}

      {/* MAPA */}
      <Box borderRadius="lg" overflow="hidden" boxShadow="md" mb={8}>
        <MapContainer
          center={centro}
          zoom={12}
          style={{ height: "420px", width: "100%" }}
        >
          <RecentrarMapa centro={centro} />

          <TileLayer
            attribution="&copy; OpenStreetMap contributors"
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {/* El barrio buscado, para ver dónde quedan las salas cercanas */}
          {!loading && salas.length === 0 && cercanas.length > 0 && barrio && (
            <CircleMarker
              center={centro}
              radius={14}
              pathOptions={{ color: "#2563eb", fillColor: "#2563eb", fillOpacity: 0.2 }}
            >
              <Tooltip permanent direction="top">
                {formatearBarrio(barrio)}
              </Tooltip>
            </CircleMarker>
          )}

          {/* MARCADORES */}
          {salasConCoords.map((sala) => (
            <Marker key={sala.id} position={[sala.latitud, sala.longitud]}>
              <Popup>
                <strong>{sala.nombre}</strong>
                <p>{sala.direccion}</p>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </Box>

      {/* CARDS */}
      <VStack gap={4} align="stretch">

        {!loading && salas.length === 0 && (
          <Box p={6} bg="gray.50" borderRadius="md" textAlign="center">
            <Text>
              {cercanas.length > 0
                ? `Todavía no hay salas cargadas en ${formatearBarrio(barrio ?? "")}, pero estas están cerca:`
                : "No se encontraron salas en este barrio."}
            </Text>
            <Text fontSize="sm" color="gray.600" mt={2}>
              ¿Conocés una sala en la zona?{" "}
              <Link asChild color="blue.600" fontWeight="medium">
                <RouterLink to="/cargar-sala">Publicala</RouterLink>
              </Link>
            </Text>
          </Box>
        )}

        {salas.map((sala) => (
          <TarjetaSala key={sala.id} sala={sala} onClick={() => abrirDetalle(sala)} />
        ))}

        {cercanas.map((sala) => (
          <TarjetaSala
            key={sala.id}
            sala={sala}
            distanciaKm={sala.distancia_km}
            onClick={() => abrirDetalle(sala)}
          />
        ))}

      </VStack>

      <DetalleDeLaSala
        open={open}
        onClose={onClose}
        sala={salaSeleccionada}
      />
    </Box>
  )
}