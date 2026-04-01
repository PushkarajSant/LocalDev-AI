import { useState, useRef } from "react";

/**
 * ChatInput — User input box with submit button.
 *
 * @param {{ onSubmit: function, isStreaming: boolean, onCancel: function }} props
 */
export default function ChatInput({ onSubmit, isStreaming, onCancel }) {
    const [input, setInput] = useState("");
    const textareaRef = useRef(null);

    const handleSubmit = (e) => {
        e.preventDefault();
        const trimmed = input.trim();
        if (!trimmed || isStreaming) return;
        onSubmit(trimmed);
        setInput("");
        if (textareaRef.current) {
            textareaRef.current.style.height = "auto";
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSubmit(e);
        }
    };

    const handleInput = (e) => {
        setInput(e.target.value);
        // Auto-resize textarea
        const el = e.target;
        el.style.height = "auto";
        el.style.height = Math.min(el.scrollHeight, 160) + "px";
    };

    return (
        <form
            onSubmit={handleSubmit}
            className="flex items-end gap-3 px-3 py-2 bg-surface-card rounded-3xl shadow-lg border border-surface-border w-full"
        >
            <div className="flex-1 relative">
                <textarea
                    ref={textareaRef}
                    value={input}
                    onChange={handleInput}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask LocalDev AI..."
                    rows={1}
                    className="w-full pl-4 py-3 bg-transparent border-none outline-none ring-0
                     text-text-primary placeholder-text-muted font-sans text-[15px]
                     resize-none transition-smooth"
                    disabled={isStreaming}
                    id="chat-input"
                />
            </div>

            {isStreaming ? (
                <button
                    type="button"
                    onClick={onCancel}
                    className="px-5 py-3 bg-accent-red/20 text-accent-red border border-accent-red/30
                     rounded-lg font-medium text-sm hover:bg-accent-red/30
                     transition-smooth flex items-center gap-2"
                    id="cancel-button"
                >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                    Cancel
                </button>
            ) : (
                <button
                    type="submit"
                    disabled={!input.trim()}
                    className="px-5 py-3 bg-accent-blue text-white rounded-lg font-medium text-sm
                     hover:bg-blue-600 disabled:opacity-40 disabled:cursor-not-allowed
                     transition-smooth flex items-center gap-2"
                    id="submit-button"
                >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
                    </svg>
                    Send
                </button>
            )}
        </form>
    );
}
