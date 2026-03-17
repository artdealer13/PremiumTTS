const DEFAULT_PRESETS = {
    quality: { speed: "1.0", emotion: "good", style: "neutral", useSsml: false },
    expressive: { speed: "0.95", emotion: "good", style: "friendly", useSsml: true },
    fast: { speed: "1.2", emotion: "neutral", style: "default", useSsml: false },
};

export class VoicePresets {
    constructor(options = {}) {
        this.state = options.state;
        this.elements = options.elements;
        this.notify = options.notify;
        this.presets = options.presets || DEFAULT_PRESETS;
    }

    apply(presetId) {
        if (!presetId || presetId === "custom") {
            this.state.activePreset = "custom";
            return;
        }

        const preset = this.presets[presetId];
        if (!preset) return;

        this.state.isApplyingPreset = true;
        this.state.activePreset = presetId;

        if (this.elements.speed) this.elements.speed.value = preset.speed;
        if (this.elements.emotion) this.elements.emotion.value = preset.emotion;
        if (this.elements.style) this.elements.style.value = preset.style;
        if (this.elements.useSsml) this.elements.useSsml.checked = !!preset.useSsml;

        this.state.isApplyingPreset = false;
        this.notify?.show(`🎛️ Пресет применён: ${presetId}`, "info");
    }

    markCustom() {
        if (this.state.isApplyingPreset) return;
        if (!this.elements.qualityPreset || this.elements.qualityPreset.value === "custom") return;
        this.elements.qualityPreset.value = "custom";
        this.state.activePreset = "custom";
    }
}

export default VoicePresets;
