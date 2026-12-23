import {
  Box,
  VStack,
  HStack,
  DialogRoot,
  DialogBackdrop,
  DialogContent,
  DialogHeader,
  DialogBody,
  DialogCloseTrigger,
  DialogPositioner
} from "@chakra-ui/react"
import { Text , Link, Button } from "@chakra-ui/react"
import { useState } from "react"
import type { Props } from "../types/sala"
import { MapPin, Instagram, Phone, Award } from "lucide-react"
import ResumenOpiniones from "./resumenOpiniones"
import FormularioOpinion from "./formularioOpinion"
import { linkInstagram, linkWhatsapp } from "../utils/formateo"

export default function SalaDetalleDialog({ open, onClose, sala }: Props) {
  const [opinando, setOpinando] = useState(false)

  // Al cerrar, el formulario de opinión vuelve a quedar escondido
  const cerrar = () => {
    setOpinando(false)
    onClose()
  }

  return (
    <DialogRoot
      open={open}
      onOpenChange={(details) => {
        if (!details.open) cerrar()
      }}
    >
      <DialogBackdrop />

      <DialogPositioner>
        <DialogContent bg="white" p={6} borderRadius="xl" boxShadow="xl">
          <DialogHeader fontSize="xl" fontWeight="bold">
            {sala?.nombre}
          </DialogHeader>

          <DialogCloseTrigger />

          <DialogBody>
            {sala && (
              <VStack align="start" gap={4} mt={2}>
                <HStack gap={2}>
                  <MapPin size={18} color="#666"/>
                  <Text color="gray.600">
                    {sala.direccion}, {sala.barrio}
                  </Text>
                </HStack>

                {sala.instagram && (
                  <HStack gap={2}>
                    <Instagram size={18} color="#E1306C"/>
                    <Link
                      href={linkInstagram(sala.instagram)}
                      target="_blank"
                      fontWeight="medium"
                    >
                      @{sala.instagram}
                    </Link>  
                  </HStack>
                  
                )}

                {sala.telefono_whatsapp && (
                  <HStack gap={2}>
                    <Phone size={18} color="green"/>
                    <Link
                      href={linkWhatsapp(sala.telefono_whatsapp)}
                      target="_blank"
                    >
                      {sala.telefono_whatsapp}
                    </Link>
                  </HStack>
                
                )}

                <VStack align="start" gap={2} w="100%" pt={2} borderTopWidth="1px">
                  <HStack gap={2}>
                    <Award size={18} color="grey"/>
                    <Text fontWeight="medium">Opiniones de músicos</Text>
                  </HStack>
                  <ResumenOpiniones resumen={sala.resumen} />

                  {opinando ? (
                    <Box pt={2} w="100%">
                      <FormularioOpinion key={sala.id} salaId={sala.id} />
                    </Box>
                  ) : (
                    <Button
                      variant="outline"
                      size="sm"
                      mt={2}
                      onClick={() => setOpinando(true)}
                    >
                      Dejar mi opinión
                    </Button>
                  )}
                </VStack>

              </VStack>
            )}
          </DialogBody>
        </DialogContent>
      </DialogPositioner>
    </DialogRoot>
  )
}