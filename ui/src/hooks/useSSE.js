import { useState, useCallback, useRef } from "react";
import { submitTask } from "../api/agent";

/**
 * Custom hook for Server-Sent Events streaming from the agent.
 *
 * Manages the full lifecycle of a task submission:
 * - Submitting a task
 * - Receiving streamed events
 * - Cancelling in-progress tasks
 * - Error handling and reconnection
 *
 * @returns {{
 *   messages: Array,
 *   isStreaming: boolean,
 *   error: string|null,
 *   submitTask: function,
 *   cancelTask: function,
 *   clearMessages: function
 * }}
 */
export function useSSE() {
    const [messages, setMessages] = useState([]);
    const [isStreaming, setIsStreaming] = useState(false);
    const [error, setError] = useState(null);
    const controllerRef = useRef(null);

    const handleSubmitTask = useCallback((task) => {
        setIsStreaming(true);
        setError(null);

        // Add user message
        setMessages((prev) => [
            ...prev,
            { type: "user", content: task, timestamp: Date.now() },
        ]);

        const controller = submitTask(
            task,
            // onEvent — handle each streamed event
            (event) => {
                setMessages((prev) => [
                    ...prev,
                    { ...event, timestamp: Date.now() },
                ]);
            },
            // onError
            (errMsg) => {
                setError(errMsg);
                setIsStreaming(false);
            },
            // onDone
            () => {
                setIsStreaming(false);
                controllerRef.current = null;
            }
        );

        controllerRef.current = controller;
    }, []);

    const cancelTask = useCallback(() => {
        if (controllerRef.current) {
            controllerRef.current.abort();
            controllerRef.current = null;
            setIsStreaming(false);
            setMessages((prev) => [
                ...prev,
                {
                    type: "status",
                    message: "Task cancelled by user",
                    timestamp: Date.now(),
                },
            ]);
        }
    }, []);

    const clearMessages = useCallback(() => {
        setMessages([]);
        setError(null);
    }, []);

    return {
        messages,
        isStreaming,
        error,
        submitTask: handleSubmitTask,
        cancelTask,
        clearMessages,
    };
}
