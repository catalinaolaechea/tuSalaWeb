export function formatearBarrio(nombre: string) {
  return nombre
    .toLowerCase()
    .split(" ")
    .map(p => p.charAt(0).toUpperCase() + p.slice(1))
    .join(" ")
}

export function formatearDistancia(km: number) {
  if (km < 1) return `a ${Math.round(km * 10) * 100} m`
  return `a ${km.toLocaleString("es-AR", { maximumFractionDigits: 1 })} km`
}

export function linkWhatsapp(telefono: string) {
  let digitos = telefono.replace(/\D/g, "")
  if (digitos.startsWith("0")) digitos = digitos.slice(1) // 011... -> 11...
  if (!digitos.startsWith("54")) digitos = `549${digitos}`
  return `https://wa.me/${digitos}`
}

export function linkInstagram(usuario: string) {
  return `https://instagram.com/${usuario.replace(/^@/, "")}`
}

// Abre Google Maps con el recorrido hasta la sala, desde donde esté la persona
export function linkComoLlegar(latitud: number, longitud: number) {
  return `https://www.google.com/maps/dir/?api=1&destination=${latitud},${longitud}`
}