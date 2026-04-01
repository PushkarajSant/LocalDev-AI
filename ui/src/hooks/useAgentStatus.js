import { useState, useEffect, useCallback } from "react";
import { fetchHealth } from "../api/agent";

/**
 * Hook to poll the agent's /health endpoint and track LLM readiness.
 *
 * Polls every 10 seconds while the status is not "ready",
 * then slows to every 30 seconds once healthy.
 *
 * @returns {{
 *   status: string,
 *   llmConnected: boolean,
 *   toolsCount: number,
 *   isLoading: boolean,
 *   error: string|null,
 *   refresh: function
 * }}
 */
export function useAgentStatus() {
    const [status, setStatus] = useState("initializing");
    const [llmConnected, setLlmConnected] = useState(false);
    const [toolsCount, setToolsCount] = useState(0);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState(null);

    const checkHealth = useCallback(async () => {
        try {
            const data = await fetchHealth();
            setStatus(data.status);
            setLlmConnected(data.llm_connected);
            setToolsCount(data.tools_registered);
            setError(null);
        } catch (err) {
            setStatus("llm_unavailable");
            setLlmConnected(false);
            setError(err.message);
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        checkHealth();

        // Poll at different intervals based on status
        const interval = setInterval(
            checkHealth,
            status === "ready" ? 30000 : 10000
        );

        return () => clearInterval(interval);
    }, [checkHealth, status]);

    return {
        status,
        llmConnected,
        toolsCount,
        isLoading,
        error,
        refresh: checkHealth,
    };
}
