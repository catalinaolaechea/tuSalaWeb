import axios from "axios"

// La dirección del backend sale de frontend/.env (VITE_API_URL).
// Si no está definida, se usa el backend local.
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "http://localhost:8000",
})