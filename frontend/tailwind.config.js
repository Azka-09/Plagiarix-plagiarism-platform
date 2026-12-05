/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50: "#ECFDF5", 100: "#D1FAE5", 500: "#10B981", 600: "#059669", 700: "#047857", 800: "#065F46" },
        navy: { 700: "#1E3A5F", 800: "#172554", 900: "#102A43" },
        ivory: { 50: "#F7FAF9", 100: "#F1F5F4" },
        gold: { 300: "#E9D5A1", 400: "#D6B56D", 500: "#C29D4E" },
        ink: "#172B4D",
        muted: "#64748B",
        line: "#E2E8F0",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "Consolas", "monospace"],
        urdu: ["Noto Nastaliq Urdu", "Noto Naskh Arabic", "serif"],
        arabic: ["Noto Naskh Arabic", "serif"],
        gurmukhi: ["Noto Sans Gurmukhi", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(16, 42, 67, 0.04), 0 4px 16px rgba(16, 42, 67, 0.05)",
      },
    },
  },
  plugins: [],
};
