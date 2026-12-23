import {
  Box,
  Heading,
  Input,
  Button,
  VStack,
  HStack,
  Field,
  Text,
} from "@chakra-ui/react"
import { useEffect, useState } from "react"
import { buscarSalasPorNombre, crearSala } from "../services/salas"
import { Stars } from "../utils/starsRender"
import { useTitle } from "../hooks/useTitle"
import type { SalaParecida } from "../types/sala"
import SelectorPrecio from "../componentes/selectorPrecio"
import FormularioOpinion from "../componentes/formularioOpinion"

// Espera a que la persona deje de escribir antes de buscar (milisegundos)
const ESPERA_BUSQUEDA = 400

export default function CargarSala() {

  useTitle("TuSala | Publicar Sala")

  const [nombre, setNombre] = useState("")
  const [ubicacion, setUbicacion] = useState("")
  const [contacto, setContacto] = useState("")
  const [calificacion, setCalificacion] = useState<number | null>(null)
  const [precio, setPrecio] = useState<number | null>(null)
  const [enviado, setEnviado] = useState(false)

  // "¿Es alguna de estas?": salas aprobadas con un nombre parecido.
  // Guardamos para qué nombre son, así no mostramos resultados de algo viejo.
  const [parecidas, setParecidas] = useState<{ nombre: string; salas: SalaParecida[] } | null>(null)
  const [salaElegida, setSalaElegida] = useState<SalaParecida | null>(null)

  useEffect(() => {
    const buscado = nombre.trim()
    if (buscado.length < 3) return

    let cancelado = false
    const espera = setTimeout(async () => {
      try {
        const salas = await buscarSalasPorNombre(buscado)
        if (!cancelado) setParecidas({ nombre: buscado, salas })
      } catch (error) {
        console.error(error) // si falla, simplemente no mostramos sugerencias
      }
    }, ESPERA_BUSQUEDA)

    // Si sigue escribiendo, cancelamos la búsqueda anterior
    return () => {
      cancelado = true
      clearTimeout(espera)
    }
  }, [nombre])

  const sugerencias =
    parecidas && parecidas.nombre === nombre.trim() && nombre.trim().length >= 3
      ? parecidas.salas
      : []

  const enviarSala = async () => {
    try {

      let telefono_whatsapp = null
      let instagram = null

      // si el texto tiene letras, asumimos que es Instagram
      const tieneLetras = /[a-zA-Z]/.test(contacto)

      if (tieneLetras) {
        instagram = contacto
      } else {
        telefono_whatsapp = contacto
      }

      await crearSala({
        nombre,
        direccion: ubicacion,
        telefono_whatsapp,
        instagram,
        precio,
        calificacion,
      })

      setEnviado(true)

    } catch (error) {
      console.error(error)
      alert("Error al enviar la sala")
    }
}

const resetForm = () => {
  setNombre("")
  setUbicacion("")
  setContacto("")
  setPrecio(null)
  setCalificacion(null)
  setEnviado(false)
  setSalaElegida(null)
}

if (salaElegida) {
  return (
    <Box
      minH="100vh"
      display="flex"
      alignItems="flex-start"
      justifyContent="center"
      pt={120}
      px={4}
    >
      <VStack gap={6} maxW="500px" w="100%" align="start">
        <Heading size="xl">Tu opinión sobre {salaElegida.nombre}</Heading>
        <Text color="gray.600">
          {salaElegida.direccion}
          {salaElegida.barrio ? ` · ${salaElegida.barrio}` : ""}
        </Text>

        <FormularioOpinion salaId={salaElegida.id} />

        <Button variant="ghost" onClick={() => setSalaElegida(null)}>
          No es esta, quiero cargar una sala nueva
        </Button>
      </VStack>
    </Box>
  )
}

if (enviado) {
  return (
    <Box 
      minH="100vh" 
      display="flex" 
      alignItems="flex-start" 
      justifyContent="center" 
      pt={10} 
      px={4}
    >
      <Box
        bg="white"
        p={10}
        borderRadius="lg"
        boxShadow="md"
        textAlign="center"
        maxW="400px"
      >
        <Heading size="lg" mb={4}>
          ¡Gracias por tu aporte! 🎵
        </Heading>

        <Box mb={6}>
          La sala fue enviada para revisión.  
          Cuando sea aprobada aparecerá en el mapa.
        </Box>

        <Button colorPalette="blue" onClick={resetForm}>
          Enviar otra sala
        </Button>
      </Box>
    </Box>
  )
}


  return(
    <Box 
      minH="100vh" 
      display="flex" 
      alignItems="flex-start" 
      justifyContent="center" 
      pt={120} 
      px={4}
    >
      <VStack gap={6} maxW="500px" w="100%">

        <Heading size="xl" textAlign="center">
          Cargar nueva sala
        </Heading>

        <Field.Root>
          <Field.Label>Nombre de la sala</Field.Label>
          <Input 
            placeholder="Ej: Sala Rock Palermo" 
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
          />
        </Field.Root>

        {sugerencias.length > 0 && (
          <Box w="100%" p={4} bg="blue.50" borderRadius="md">
            <Text fontWeight="medium" mb={1}>
              ¿Es alguna de estas?
            </Text>
            <Text fontSize="sm" color="gray.600" mb={3}>
              Si la sala ya está en tuSala, podés dejar tu opinión sin cargarla de nuevo.
            </Text>

            <VStack align="stretch" gap={2}>
              {sugerencias.map((sala) => (
                <HStack key={sala.id} justify="space-between" bg="white" p={2} borderRadius="md">
                  <Box>
                    <Text fontWeight="medium">{sala.nombre}</Text>
                    <Text fontSize="sm" color="gray.600">
                      {sala.direccion}
                    </Text>
                  </Box>
                  <Button size="sm" colorPalette="blue" onClick={() => setSalaElegida(sala)}>
                    Es esta
                  </Button>
                </HStack>
              ))}
            </VStack>
          </Box>
        )}

        <Field.Root>
          <Field.Label>Ubicación</Field.Label>
          <Input
            placeholder="Ej: Palermo"
            value={ubicacion}
            onChange={(e) => setUbicacion(e.target.value)}
          />
        </Field.Root>

        <Field.Root>
          <Field.Label>Red social / Contacto</Field.Label>
            <Input
              placeholder="Instagram o teléfono"
              value={contacto}
              onChange={(e) => setContacto(e.target.value)}
            />
        </Field.Root>

        <Field.Root>
          <Field.Label>Precio estimado</Field.Label>

          <SelectorPrecio precio={precio} onChange={setPrecio} />
        </Field.Root>

        <Field.Root>
          <Field.Label>Calificación</Field.Label>

          <HStack>
            <Stars
              calificacion={calificacion ?? 0}
              onChange={(value) => setCalificacion(value)}
            />
          </HStack>

        </Field.Root>

        <Button 
          colorPalette="blue" 
          w="100%"
          onClick={enviarSala}
        >
          Enviar
        </Button>

      </VStack>
    </Box>
  )
}