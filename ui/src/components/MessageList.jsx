import { useRef, useEffect } from "react";
import MessageBubble from "./MessageBubble";
import ToolCallCard from "./ToolCallCard";
import ThinkingBlock from "./ThinkingBlock";
import StreamingIndicator from "./StreamingIndicator";

/**
 * MessageList — Scrollable message history.
 *
 * Renders different event types with appropriate components.
 * Auto-scrolls to bottom on new messages.
 *
 * @param {{ messages: Array, isStreaming: boolean }} props
 */
export default function MessageList({ messages, isStreaming }) {
    const bottomRef = useRef(null);

    // Auto-scroll to bottom on new messages
    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    if (messages.length === 0) {
        return (
            <div className="flex-1 flex flex-col items-center justify-center p-8 mt-12">
                <div className="w-full max-w-3xl animate-fade-in">
                    <h2 className="text-[44px] leading-tight font-medium text-transparent bg-clip-text bg-gradient-to-r from-accent-primary to-accent-purple mb-2">
                        Hello, Developer
                    </h2>
                    <h3 className="text-4xl font-medium text-surface-border mb-12">
                        How can I help you code today?
                    </h3>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        {[
                            "Create a Python FastAPI project",
                            "Generate code documentation",
                            "Show system information",
                        ].map((example, i) => (
                            <div
                                key={i}
                                className="text-sm text-text-secondary bg-surface-card hover:bg-surface-hover cursor-pointer border border-surface-border
                               rounded-2xl px-4 py-4 text-left transition-smooth font-medium shadow-sm hover:shadow-md h-24 flex items-end"
                            >
                                {example}
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="flex-1 overflow-y-auto p-4 space-y-3" id="message-list">
            {messages.map((msg, i) => {
                switch (msg.type) {
                    case "user":
                        return <MessageBubble key={i} role="user" content={msg.content} />;

                    case "status":
                        return <MessageBubble key={i} role="system" content={msg.message} />;

                    case "thinking":
                        return <ThinkingBlock key={i} content={msg.content} />;

                    case "plan":
                        return (
                            <MessageBubble key={i} role="assistant">
                                <div className="space-y-1">
                                    <p className="text-sm font-medium text-accent-blue mb-2">
                                        📋 Plan ({msg.steps?.length || 0} steps)
                                    </p>
                                    {msg.steps?.map((step, j) => (
                                        <div
                                            key={j}
                                            className="text-xs text-text-secondary flex items-start gap-2"
                                        >
                                            <span className="text-text-muted font-mono mt-0.5">
                                                {j + 1}.
                                            </span>
                                            <span>
                                                <code className="text-accent-purple">{step.tool}</code>
                                                {" — "}
                                                {step.description || JSON.stringify(step.args)}
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            </MessageBubble>
                        );

                    case "step_start":
                        return (
                            <ToolCallCard
                                key={i}
                                tool={msg.tool}
                                args={msg.args}
                                status="running"
                            />
                        );

                    case "step_result":
                        return (
                            <ToolCallCard
                                key={i}
                                tool={messages[i - 1]?.tool || "unknown"}
                                args={messages[i - 1]?.args || {}}
                                status={msg.success ? "success" : "error"}
                                output={msg.output}
                                durationMs={msg.duration_ms}
                            />
                        );

                    case "complete":
                        return (
                            <MessageBubble key={i} role="assistant">
                                <div className="flex items-start gap-2">
                                    <span className="text-accent-green text-lg">✓</span>
                                    <div>
                                        <p className="text-sm font-medium text-accent-green">
                                            Task Complete
                                        </p>
                                        <p className="text-xs text-text-secondary mt-1">
                                            {msg.summary}
                                        </p>
                                        <p className="text-xs text-text-muted mt-1">
                                            {msg.steps_completed} steps · {msg.duration_ms}ms
                                        </p>
                                    </div>
                                </div>
                            </MessageBubble>
                        );

                    case "error":
                        return (
                            <MessageBubble key={i} role="error">
                                <div className="flex items-start gap-2">
                                    <span className="text-accent-red text-lg">✗</span>
                                    <div>
                                        <p className="text-sm font-medium text-accent-red">Error</p>
                                        <p className="text-xs text-text-secondary mt-1">
                                            {msg.message}
                                        </p>
                                    </div>
                                </div>
                            </MessageBubble>
                        );

                    default:
                        return null;
                }
            })}

            {isStreaming && <StreamingIndicator />}
            <div ref={bottomRef} />
        </div>
    );
}
