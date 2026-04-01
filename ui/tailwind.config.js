/** @type {import('tailwindcss').Config} */
export default {
    content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
    theme: {
        extend: {
            colors: {
                surface: {
                    bg: "#131314",
                    card: "#1e1f20",
                    hover: "#282a2c",
                    border: "rgba(255, 255, 255, 0.1)",
                },
                accent: {
                    primary: "#a8c7fa", // Gemini blue tint
                    blue: "#3b82f6",
                    green: "#10b981",
                    red: "#ef4444",
                    purple: "#8b5cf6",
                    amber: "#f59e0b",
                },
                text: {
                    primary: "#e3e3e3",
                    secondary: "#c4c7c5",
                    muted: "#8e918f",
                },
            },
            fontFamily: {
                sans: ["Inter", "system-ui", "sans-serif"],
                mono: ["JetBrains Mono", "Fira Code", "monospace"],
            },
            animation: {
                "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
                "fade-in": "fadeIn 0.3s ease-in-out",
                "slide-up": "slideUp 0.3s ease-out",
            },
            keyframes: {
                fadeIn: {
                    "0%": { opacity: "0" },
                    "100%": { opacity: "1" },
                },
                slideUp: {
                    "0%": { opacity: "0", transform: "translateY(10px)" },
                    "100%": { opacity: "1", transform: "translateY(0)" },
                },
            },
        },
    },
    plugins: [],
};
