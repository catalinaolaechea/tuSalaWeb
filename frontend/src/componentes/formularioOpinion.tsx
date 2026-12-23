import { Box, Button, Field, HStack, Text, VStack } from "@chakra-ui/react"
import { useState } from "react"
import { opinarSobreSala } from "../services/salas"
import { Stars } from "../utils/starsRender"
import SelectorPrecio from "./selectorPrecio"

type Props = {
  salaId: number
}

type Estado = "completando" | "enviando" | "enviada" | "error"

export default function FormularioOpinion({ salaId }: Props) {
  const [calificacion, setCalificacion] = useState<number | null>(null)
  const [precio, setPrecio] = useState<number | null>(null)
  const [estado, setEstado] = useState<Estado>("completando")

  const vacia = calificacion === null && precio === null

  const enviar = async () => {
    setEstado("enviando")
    try {
      await opinarSobreSala(salaId, { calificacion, precio })
      setEstado("enviada")
    } catch (error) {
      console.error(error)
      setEstado("error")
    }
  }

  if (estado === "enviada") {
    return (
      <Box p={4} bg="green.50" borderRadius="md" w="100%">
        <Text fontWeight="medium">¡Gracias! 🎵</Text>
        <Text color="gray.600" fontSize="sm">
          Tu opinión se publica cuando la revisemos.
        </Text>
      </Box>
    )
  }

  return (
    <VStack align="start" gap={4} w="100%">
      <Field.Root>
        <Field.Label>¿Cómo la calificás?</Field.Label>
        <HStack>
          <Stars calificacion={calificacion ?? 0} onChange={setCalificacion} />
        </HStack>
      </Field.Root>

      <Field.Root>
        <Field.Label>¿Qué te pareció el precio?</Field.Label>
        <SelectorPrecio precio={precio} onChange={setPrecio} />
      </Field.Root>

      {estado === "error" && (
        <Text color="red.600" fontSize="sm">
          No pudimos enviar tu opinión. Probá de nuevo en un rato.
        </Text>
      )}

      <Button
        colorPalette="blue"
        w="100%"
        onClick={enviar}
        disabled={vacia}
        loading={estado === "enviando"}
      >
        Enviar opinión
      </Button>
    </VStack>
  )
}