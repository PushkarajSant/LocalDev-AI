/**
 * StatusBar — Shows LLM connection status with pulsing indicator.
 *
 * @param {{ status: string, llmConnected: boolean, toolsCount: number }} props
 */
export default function StatusBar({ status, llmConnected, toolsCount }) {
    const statusConfig = {
        ready: {
            color: "bg-accent-green",
            text: "LLM Ready",
            glow: true,
        },
        initializing: {
            color: "bg-accent-amber",
            text: "Initializing...",
            glow: false,
        },
        llm_unavailable: {
            color: "bg-accent-red",
            text: "LLM Unavailable",
            glow: false,
        },
    };

    const config = statusConfig[status] || statusConfig.llm_unavailable;

    return (
        <div className="flex items-center gap-4 text-xs text-text-muted" id="status-bar">
            <div className="flex items-center gap-1.5">
                <span
                    className={`w-2 h-2 rounded-full ${config.color} ${config.glow ? "pulse-glow" : ""}`}
                />
                <span className={llmConnected ? "text-text-secondary" : "text-accent-red"}>
                    {config.text}
                </span>
            </div>
            {toolsCount > 0 && (
                <span className="text-text-muted">
                    {toolsCount} tools
                </span>
            )}
        </div>
    );
}
