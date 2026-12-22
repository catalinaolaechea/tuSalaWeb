import { Star, StarHalf } from "lucide-react"
import type {StarsProps} from "../types/sala"

const DORADO = "gold"
const GRIS = "#ccc"

export function Stars({ calificacion, onChange, size = 20 }: StarsProps) {
  const max = 5

  return (
    <>
      {Array.from({ length: max }).map((_, i) => {
        const value = i + 1
        const llena = calificacion >= value
        // Media estrella: 4,5 -> 4 llenas y la quinta por la mitad
        const media = !llena && calificacion >= value - 0.5

        return (
          <span
            key={value}
            style={{
              position: "relative",
              display: "inline-flex",
              cursor: onChange ? "pointer" : "default",
            }}
            onClick={() => onChange?.(value)}
          >
            <Star
              size={size}
              fill={llena ? DORADO : "none"}
              color={llena ? DORADO : GRIS}
            />
            {media && (
              <StarHalf
                size={size}
                fill={DORADO}
                color={DORADO}
                style={{ position: "absolute", left: 0, top: 0 }}
              />
            )}
          </span>
        )
      })}
    </>
  )
}