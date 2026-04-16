export const StatusState = {
    loading: "loading",
    processing: "processing",
    error: "error",
    partial: "partial",
    success: "success",
    idle: "idle",
};

export function normalizeStatusState(state) {
    const value = String(state || "idle").toLowerCase();
    if (Object.values(StatusState).includes(value)) {
        return value;
    }
    return StatusState.idle;
}
