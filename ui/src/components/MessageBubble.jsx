/**
 * MessageBubble — Individual message with role-based styling.
 *
 * @param {{ role: 'user'|'assistant'|'system'|'error', content?: string, children?: React.ReactNode }} props
 */
export default function MessageBubble({ role, content, children }) {
    const styles = {
        user: "bg-surface-hover ml-auto max-w-[85%] rounded-[24px] rounded-br-[8px] p-4 text-[15px]",
        assistant: "bg-transparent mr-auto max-w-full p-4 w-full text-[15px]",
        system: "bg-surface-card/30 border border-surface-border mx-auto text-center rounded-2xl max-w-2xl py-2 px-4 text-xs",
        error: "bg-accent-red/10 border border-accent-red/20 mr-auto p-4 rounded-2xl",
    };

    const icons = {
        user: null, // Gemini users don't have icons inside the bubble typically
        assistant: "✨", // Gemini sparkle
        system: "ℹ️",
        error: "⚠️",
    };

    return (
        <div className={`animate-slide-up ${role === 'system' || role === 'error' ? styles[role] : styles[role] || styles.assistant}`}>
            <div className="flex items-start gap-3">
                {icons[role] && <span className="text-xl mt-0.5 shrink-0">{icons[role]}</span>}
                <div className="flex-1 min-w-0">
                    {children || (
                        <p className={`whitespace-pre-wrap break-words ${role === 'user' ? 'text-text-primary' : 'text-text-secondary leading-relaxed'}`}>
                            {content}
                        </p>
                    )}
                </div>
            </div>
        </div>
    );
}
