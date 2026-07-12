/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#172033",
        line: "#d8deea",
        panel: "#f7f9fc",
        brand: "#2357c5"
      }
    },
  },
  plugins: [],
};

