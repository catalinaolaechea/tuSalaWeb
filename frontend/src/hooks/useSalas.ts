import { useEffect, useState } from "react"
import { getSalas } from "../services/salas"
import type { Sala, SalaCercana } from "../types/sala"

const CENTRO_CABA: [number, number] = [-34.6037, -58.3816]

type Resultado = {
  barrio: string | null
  salas: Sala[]
  cercanas: SalaCercana[]
  centro: [number, number]
}

export function useSalas(barrio: string | null) {
  const [resultado, setResultado] = useState<Resultado | null>(null)

  useEffect(() => {
    let cancelado = false

    getSalas(barrio)
      .then((res) => {
        if (cancelado) return
        const centro = res.data.centro
        setResultado({
          barrio,
          salas: res.data.salas,
          centro: centro ? [centro.lat, centro.lng] : CENTRO_CABA,
          cercanas: res.data.cercanas ?? [],
        })
      })
      .catch((err) => {
        console.error(err)
        if (cancelado) return
          setResultado({ 
            barrio, 
            salas: [], 
            cercanas: [], 
            centro: CENTRO_CABA 
          })
      })

    return () => {
      cancelado = true
    }
  }, [barrio])

  const loading = resultado?.barrio !== barrio

  return {
    salas: loading ? [] : resultado.salas,
    centro: resultado?.centro ?? CENTRO_CABA,
    loading,
    cercanas: loading ? [] : resultado.cercanas,
  }
}