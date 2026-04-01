/**
 * API client for communicating with the LocalDev AI agent backend.
 *
 * Provides methods for:
 * - Submitting tasks (returns ReadableStream for SSE)
 * - Fetching health status
 * - Listing tools
 * - Managing workspace files
 */

const API_BASE = "/api";

/**
 * Submit a task to the agent and receive an SSE stream.
 *
 * Uses fetch with ReadableStream (not native EventSource) to support POST.
 * Returns an AbortController for cancellation.
 *
 * @param {string} task - Natural language task description.
 * @param {function} onEvent - Callback receiving parsed JSON event objects.
 * @param {function} onError - Callback receiving error messages.
 * @param {function} onDone - Callback when stream ends.
 * @returns {{ abort: function }} Controller with abort method.
 */
export function submitTask(task, onEvent, onError, onDone) {
    const controller = new AbortController();

    (async () => {
        try {
            const response = await fetch(`${API_BASE}/task`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ task }),
                signal: controller.signal,
            });

            if (!response.ok) {
                onError(`Server error: ${response.status} ${response.statusText}`);
                return;
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                buffer = lines.pop() || "";

                for (const line of lines) {
                    const trimmed = line.trim();
                    if (trimmed.startsWith("data: ")) {
                        try {
                            const data = JSON.parse(trimmed.slice(6));
                            onEvent(data);
                        } catch {
                            // Skip malformed JSON
                        }
                    }
                }
            }

            onDone?.();
        } catch (err) {
            if (err.name !== "AbortError") {
                onError(err.message || "Connection failed");
            }
        }
    })();

    return { abort: () => controller.abort() };
}

/**
 * Fetch agent health status.
 * @returns {Promise<object>} Health response object.
 */
export async function fetchHealth() {
    const response = await fetch(`${API_BASE}/health`);
    if (!response.ok) throw new Error(`Health check failed: ${response.status}`);
    return response.json();
}

/**
 * Fetch list of available tools.
 * @returns {Promise<Array>} Array of tool info objects.
 */
export async function fetchTools() {
    const response = await fetch(`${API_BASE}/tools`);
    if (!response.ok) throw new Error(`Tools fetch failed: ${response.status}`);
    return response.json();
}

/**
 * Fetch workspace directory listing.
 * @returns {Promise<object>} Object with tree string and path.
 */
export async function fetchWorkspace() {
    const response = await fetch(`${API_BASE}/workspace`);
    if (!response.ok)
        throw new Error(`Workspace fetch failed: ${response.status}`);
    return response.json();
}

/**
 * Delete a file or directory from the workspace.
 * @param {string} path - Relative path within workspace.
 * @returns {Promise<object>} Deletion confirmation.
 */
export async function deleteWorkspaceItem(path) {
    const response = await fetch(
        `${API_BASE}/workspace/${encodeURIComponent(path)}`,
        { method: "DELETE" }
    );
    if (!response.ok)
        throw new Error(`Delete failed: ${response.status}`);
    return response.json();
}
