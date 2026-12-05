import axios, { AxiosError } from "axios";

export const TOKEN_KEY = "plagiarix.token";
const LEGACY_TOKEN_KEY = "sanad.token";

if (!localStorage.getItem(TOKEN_KEY) && localStorage.getItem(LEGACY_TOKEN_KEY)) {
  localStorage.setItem(TOKEN_KEY, localStorage.getItem(LEGACY_TOKEN_KEY) ?? "");
  localStorage.removeItem(LEGACY_TOKEN_KEY);
}

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? "" });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401 && localStorage.getItem(TOKEN_KEY)) {
      localStorage.removeItem(TOKEN_KEY);
      window.dispatchEvent(new Event("plagiarix:logout"));
    }
    return Promise.reject(error);
  },
);

export function errorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === "string") return detail;
    if (!error.response) return "Cannot reach the server. Check that the backend is running.";
  }
  return fallback;
}
