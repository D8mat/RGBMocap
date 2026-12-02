# Five-minute processing ranges

Offline body models accept up to 300 seconds (9,000 working frames at 30 fps): ExMR, GVHMR, FlowHMR, MAMMA, PromptHMR and GEM-X. SAM 3.1 discovery, FlowHMR hand refinement, MAMMA gravity samples and Blender scene export accept the same extended range.

FlowHMR extends deterministic rotary-position buffers after checkpoint loading, preserving every existing buffer entry and all learned weights. Full temporal context and precision remain unchanged. Quality beyond the original 5,000-frame context has not been measured.

ViDiHand2 uses a 300-second duration ceiling at its source frame rate, but its existing 2 GiB decoded-video budget may require shorter clips. PEAR is a continuous live preview, not an offline recording workflow; no automatic five-minute stop was added.

Resource Safety, memory budgets and OOM handling remain enabled. A duration limit does not guarantee sufficient RAM/VRAM. No full five-minute AI reconstruction was run. Boundary checks and both real/complex FlowHMR rotary buffers were tested to 9,000 entries, including exact preservation of the original 5,000-entry prefix.

Original FPS retains the 300-second ceiling: FlowHMR accepts up to 36,000 frames at 120 fps, and PromptHMR up to 18,000 at 60 fps. SAM tracking and FlowHMR hand refinement use the selected rate. These are admission limits, not validated full-length inference performance.
