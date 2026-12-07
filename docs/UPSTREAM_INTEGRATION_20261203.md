# Upstream integration 2026-12-03

Integrated cbc985ff8a588..7ddc40767db3 (12 commits). Adds experimental FlowHMR object tracking, optional MoSE3 setup/model management, object FBX export, internal object-track gap interpolation, negative SAM object prompts, recent projects with busy-state protection, timeline bracket trim shortcuts and preview-only video privacy.

Preserves integrated PEAR, Shadow theme, five-minute body-model limits, retargeting, custom exports and streaming. New experimental object tracking retains the upstream 1,800-frame bound. Optional MoSE3 source and weights are not installed automatically.

Fork integration: privacy updates all four MAMMA video views, camera cards and PEAR thumbnails while preserving decoded source frames for inference/export. Additional 3D views share object data but own their renderers. Existing face overlay, playblast, placement controls and collapsible panels remain available.

Validation: upstream suite with fork-aware PEAR/export expectations: 184 tests, 183 passed and one legacy PEAR-removal test intentionally skipped. Additional offscreen GUI checks covered four-camera privacy, unmodified raw frames, PEAR thumbnails and secondary-view object state. Existing seven-field stream publication, rational FPS, duration boundaries and multicamera composition checks passed. Actual Blender 4.5 FBX export/reimport confirmed box dimensions and animated world displacement. No full SAM/MoSE3 inference, clean optional installation or live receiver session was run.

Origin remains D8mat/RGBMocap. Models, projects and user settings are unchanged. Privacy controls affect workspace display; Export Preview still contains original video/audio.
