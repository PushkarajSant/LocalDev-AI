import { useState, useEffect } from "react";
import ChatInput from "./components/ChatInput";
import MessageList from "./components/MessageList";
import StatusBar from "./components/StatusBar";
import { useSSE } from "./hooks/useSSE";
import { useAgentStatus } from "./hooks/useAgentStatus";
import { fetchWorkspace } from "./api/agent";

/**
 * App — Root application component.
 *
 * Layout:
 * - Fixed header with logo + LLM status
 * - Left sidebar with workspace file tree
 * - Main content area with scrollable message list
 * - Fixed bottom bar with chat input
 */
export default function App() {
    const { messages, isStreaming, error, submitTask, cancelTask, clearMessages } =
        useSSE();
    const { status, llmConnected, toolsCount } = useAgentStatus();
    const [workspaceTree, setWorkspaceTree] = useState("");
    const [sidebarOpen, setSidebarOpen] = useState(true);

    // Refresh workspace tree after each completed task
    useEffect(() => {
        const lastMsg = messages[messages.length - 1];
        if (lastMsg?.type === "complete" || messages.length === 0) {
            fetchWorkspace()
                .then((data) => setWorkspaceTree(data.tree))
                .catch(() => setWorkspaceTree("Unable to load workspace"));
        }
    }, [messages]);

    return (
        <div className="h-screen flex flex-col bg-surface-bg">
            {/* ── Header ── */}
            <header className="flex items-center justify-between px-4 py-3 bg-surface-card border-b border-surface-border shrink-0">
                <div className="flex items-center gap-3">
                    <div className="flex items-center gap-2">
                        <span className="text-xl">🤖</span>
                        <h1 className="text-lg font-semibold text-text-primary tracking-tight">
                            LocalDev AI
                        </h1>
                    </div>
                    <span className="text-xs text-text-muted bg-surface-bg px-2 py-0.5 rounded-full border border-surface-border">
                        v0.1.0
                    </span>
                </div>

                <div className="flex items-center gap-4">
                    <StatusBar
                        status={status}
                        llmConnected={llmConnected}
                        toolsCount={toolsCount}
                    />
                    <button
                        onClick={() => setSidebarOpen(!sidebarOpen)}
                        className="text-text-muted hover:text-text-secondary transition-smooth p-1"
                        title="Toggle sidebar"
                        id="toggle-sidebar"
                    >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                                d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25H12" />
                        </svg>
                    </button>
                    <button
                        onClick={clearMessages}
                        className="text-xs text-text-muted hover:text-text-secondary
                       transition-smooth px-2 py-1 rounded border border-surface-border
                       hover:bg-surface-hover"
                        title="Clear chat history"
                        id="clear-chat"
                    >
                        Clear
                    </button>
                </div>
            </header>

            {/* ── Body ── */}
            <div className="flex flex-1 min-h-0">
                {/* Sidebar — Workspace tree */}
                {sidebarOpen && (
                    <aside className="w-[280px] shrink-0 bg-surface-card border-r border-surface-border flex flex-col">
                        <div className="px-3 py-2 border-b border-surface-border">
                            <h2 className="text-xs font-semibold text-text-muted uppercase tracking-wider">
                                Workspace
                            </h2>
                        </div>
                        <div className="flex-1 overflow-y-auto p-3">
                            <pre className="text-xs font-mono text-text-secondary whitespace-pre-wrap leading-relaxed">
                                {workspaceTree || "Empty workspace"}
                            </pre>
                        </div>
                    </aside>
                )}

                {/* Main content */}
                <main className="flex-1 flex flex-col min-w-0 bg-surface-bg items-center relative">
                    <div className="w-full max-w-4xl flex-1 flex flex-col relative">
                        <MessageList messages={messages} isStreaming={isStreaming} />

                        {/* Error banner */}
                        {error && (
                            <div className="mx-4 mb-2 px-3 py-2 bg-accent-red/10 border border-accent-red/20
                                rounded-lg text-xs text-accent-red">
                                ⚠️ {error}
                            </div>
                        )}

                        <div className="w-full px-4 pb-6 pt-2">
                            <ChatInput
                                onSubmit={submitTask}
                                isStreaming={isStreaming}
                                onCancel={cancelTask}
                            />
                        </div>
                    </div>
                </main>
            </div>
        </div>
    );
}
