import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#10212b",
        mist: "#eef4f5",
        panel: "#f7faf7",
        accent: "#d76f30",
        accentDark: "#9c4c1d",
        steel: "#5d737e",
        forest: "#1d5f57",
      },
      boxShadow: {
        soft: "0 20px 60px rgba(16, 33, 43, 0.12)",
      },
      fontFamily: {
        sans: ["Segoe UI", "Tahoma", "Geneva", "Verdana", "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;
