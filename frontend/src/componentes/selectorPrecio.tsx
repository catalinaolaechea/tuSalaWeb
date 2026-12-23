import { Button, HStack } from "@chakra-ui/react"

type Props = {
  precio: number | null
  onChange: (precio: number) => void
}

export default function SelectorPrecio({ precio, onChange }: Props) {
  return (
    <HStack>
      {[1, 2, 3].map((p) => (
        <Button
          key={p}
          variant={precio === p ? "solid" : "outline"}
          colorPalette={precio === p ? "blue" : "gray"}
          onClick={() => onChange(p)}
        >
          {"$".repeat(p)}
        </Button>
      ))}
    </HStack>
  )
}