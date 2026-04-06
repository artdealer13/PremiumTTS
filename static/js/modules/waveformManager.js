/**
 * Waveform Manager
 * Manages WaveSurfer initialization and cleanup
 */

/**
 * Factory function to create waveform manager
 * @param {Object} app - PremiumApp instance (needs resources and elements)
 * @returns {Object} Waveform manager API
 */
export function createWaveformManager(app) {
    const createWaveform = (url) => {
        // Clean up existing waveform
        if (app.resources.resultWaveform) {
            try {
                app.resources.resultWaveform.destroy();
            } catch {
                /* ignore */
            }
            app.resources.resultWaveform = null;
        }

        const waveContainer = app.elements.resultWaveform;
        if (!waveContainer || !window.WaveSurfer || typeof window.WaveSurfer.create !== "function") {
            return null;
        }

        try {
            const wave = window.WaveSurfer.create({
                container: waveContainer,
                media: app.elements.audioPlayer,
                waveColor: "rgba(148, 163, 184, 0.44)",
                progressColor: "rgba(248, 250, 252, 0.95)",
                cursorColor: "rgba(248, 250, 252, 0.7)",
                barWidth: 2,
                barGap: 2,
                barRadius: 2,
                height: 46,
                normalize: true,
            });
            wave.load(url);
            app.resources.resultWaveform = wave;
            return wave;
        } catch (e) {
            console.warn("[Waveform] Creation failed:", e);
            app.resources.resultWaveform = null;
            return null;
        }
    };

    const destroy = () => {
        if (app.resources.resultWaveform) {
            try {
                app.resources.resultWaveform.destroy();
            } catch {
                /* ignore */
            }
            app.resources.resultWaveform = null;
        }
    };

    const markAsWaiting = () => {
        if (app.elements.resultWaveform) {
            app.elements.resultWaveform.classList.add("result-waveform--waiting");
        }
    };

    const markAsReady = () => {
        if (app.elements.resultWaveform) {
            app.elements.resultWaveform.classList.remove("result-waveform--waiting");
        }
    };

    return {
        createWaveform,
        destroy,
        markAsWaiting,
        markAsReady,
    };
}
