"""Extend deterministic FlowHMR position buffers without changing learned weights."""
def extend_context(pipeline, frames, fps=30.):
    if not 1 <= frames or not 1 <= fps <= 120 or frames/fps > 300 + 1e-6:
        raise ValueError('FlowHMR supports up to 5 minutes at the selected FPS.')
    from flowhmr.network.mmdit.positional_encoding import RotaryEmbedding
    for module in pipeline.modules():
        if type(module) is not RotaryEmbedding:
            continue
        buffer = module._freqs_cos if module.use_real else module._freqs_complex
        if len(buffer) >= frames:
            continue
        # Construct on CPU with the original formula, then preserve the existing
        # prefix exactly. No position rescaling, interpolation or clip splitting.
        expanded = RotaryEmbedding(module.num_feats, frames,
            temperature=module.temperature, use_real=module.use_real,
            theta_rescale_factor=module.theta_rescale_factor,
            interpolation_factor=module.interpolation_factor)
        for name in ('_freqs_cos', '_freqs_sin', '_freqs_complex'):
            old, new = getattr(module, name), getattr(expanded, name)
            if old is not None:
                new = new.to(device=old.device, dtype=old.dtype)
                new[:len(old)].copy_(old)
                setattr(module, name, new)
        module.max_seq_len = frames
