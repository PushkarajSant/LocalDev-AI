import { useState } from "react";

/**
 * ThinkingBlock — Collapsible chain-of-thought display.
 *
 * Shows Qwen3's internal reasoning when /think mode is used.
 * Collapsed by default, styled distinctly from normal output.
 *
 * @param {{ content: string }} props
 */
export default function ThinkingBlock({ content }) {
    const [expanded, setExpanded] = useState(false);

    if (!content) return null;

    return (
        <div
            className="animate-slide-up rounded-lg border border-accent-purple/20
                 bg-accent-purple/5 p-3 mr-12 ml-12"
            id="thinking-block"
        >
            <button
                onClick={() => setExpanded(!expanded)}
                className="flex items-center gap-2 text-xs text-accent-purple/70
                   hover:text-accent-purple transition-smooth w-full text-left"
            >
                <span>🧠</span>
                <span className="font-medium">
                    {expanded ? "Hide" : "Show"} chain of thought
                </span>
                <span className="ml-auto">
                    {expanded ? "▼" : "▶"}
                </span>
            </button>

            {expanded && (
                <div className="mt-2 pt-2 border-t border-accent-purple/10">
                    <p className="text-xs text-text-muted italic leading-relaxed whitespace-pre-wrap">
                        {content}
                    </p>
                </div>
            )}
        </div>
    );
}
