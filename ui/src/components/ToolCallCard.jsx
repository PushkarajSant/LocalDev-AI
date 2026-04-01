import { useState } from "react";

/**
 * ToolCallCard — Displays a tool execution with status, args, output, and duration.
 *
 * Color-coded by tool type:
 * - Blue: commands (run_command)
 * - Green: files (file_ops)
 * - Purple: packages (package_installer)
 * - Amber: scaffold (project_scaffold, doc_generator)
 * - Default: system_info
 *
 * @param {{
 *   tool: string,
 *   args: object,
 *   status: 'running'|'success'|'error',
 *   output?: string,
 *   durationMs?: number
 * }} props
 */
export default function ToolCallCard({ tool, args, status, output, durationMs }) {
    const [showArgs, setShowArgs] = useState(false);
    const [showOutput, setShowOutput] = useState(status === "error");

    const toolColors = {
        run_command: { bg: "bg-accent-blue/10", border: "border-accent-blue/20", badge: "bg-accent-blue/20 text-accent-blue" },
        file_ops: { bg: "bg-accent-green/10", border: "border-accent-green/20", badge: "bg-accent-green/20 text-accent-green" },
        package_installer: { bg: "bg-accent-purple/10", border: "border-accent-purple/20", badge: "bg-accent-purple/20 text-accent-purple" },
        project_scaffold: { bg: "bg-accent-amber/10", border: "border-accent-amber/20", badge: "bg-accent-amber/20 text-accent-amber" },
        doc_generator: { bg: "bg-accent-amber/10", border: "border-accent-amber/20", badge: "bg-accent-amber/20 text-accent-amber" },
        system_info: { bg: "bg-surface-card", border: "border-surface-border", badge: "bg-text-muted/20 text-text-secondary" },
    };

    const colors = toolColors[tool] || toolColors.system_info;

    const statusIcons = {
        running: (
            <svg className="w-4 h-4 animate-spin text-accent-blue" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
        ),
        success: <span className="text-accent-green text-sm">✓</span>,
        error: <span className="text-accent-red text-sm">✗</span>,
    };

    return (
        <div
            className={`animate-slide-up rounded-lg border p-3 mr-12 ${colors.bg} ${colors.border}`}
            id={`tool-card-${tool}`}
        >
            {/* Header row */}
            <div className="flex items-center gap-2 mb-1">
                {statusIcons[status]}
                <span className={`text-xs font-mono px-2 py-0.5 rounded-md ${colors.badge}`}>
                    {tool}
                </span>
                {durationMs != null && (
                    <span className="text-xs text-text-muted ml-auto font-mono">
                        {(durationMs / 1000).toFixed(1)}s
                    </span>
                )}
            </div>

            {/* Collapsible args */}
            {args && Object.keys(args).length > 0 && (
                <div className="mt-2">
                    <button
                        onClick={() => setShowArgs(!showArgs)}
                        className="text-xs text-text-muted hover:text-text-secondary transition-smooth"
                    >
                        {showArgs ? "▼" : "▶"} Arguments
                    </button>
                    {showArgs && (
                        <pre className="mt-1 text-xs font-mono text-text-secondary bg-surface-bg
                            rounded-md p-2 overflow-x-auto max-h-32 overflow-y-auto">
                            {JSON.stringify(args, null, 2)}
                        </pre>
                    )}
                </div>
            )}

            {/* Output */}
            {output && (
                <div className="mt-2">
                    <button
                        onClick={() => setShowOutput(!showOutput)}
                        className="text-xs text-text-muted hover:text-text-secondary transition-smooth"
                    >
                        {showOutput ? "▼" : "▶"} Output
                    </button>
                    {showOutput && (
                        <pre className="mt-1 text-xs font-mono text-text-secondary bg-surface-bg
                            rounded-md p-2 overflow-x-auto max-h-[200px] overflow-y-auto
                            whitespace-pre-wrap break-all">
                            {output}
                        </pre>
                    )}
                </div>
            )}
        </div>
    );
}
