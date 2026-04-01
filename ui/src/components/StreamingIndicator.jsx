/**
 * StreamingIndicator — Animated "thinking" state shown during agent processing.
 */
export default function StreamingIndicator() {
    return (
        <div className="flex items-center gap-3 p-3 mr-12 animate-fade-in" id="streaming-indicator">
            <div className="flex gap-1">
                <span className="w-2 h-2 bg-accent-blue rounded-full animate-bounce [animation-delay:0ms]" />
                <span className="w-2 h-2 bg-accent-blue rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-accent-blue rounded-full animate-bounce [animation-delay:300ms]" />
            </div>
            <span className="text-sm text-text-muted">Agent is working...</span>
        </div>
    );
}
